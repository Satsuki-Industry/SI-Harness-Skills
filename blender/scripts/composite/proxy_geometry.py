"""Proxy diagnostics. Internal consistency is separate from external 3-D evidence."""
import math
import cv2
import numpy as np
from surface_geometry import projection, project


BOX_EDGES = [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),
             (0,4),(1,5),(2,6),(3,7)]


def plane_hit(pixel, pose, K, normal, point):
    pixel = np.asarray(pixel, float)
    if pixel.shape != (2,) or not np.isfinite(pixel).all():
        raise ValueError("finite two-coordinate anchor required")
    P = projection(pose)
    origin = np.asarray(pose, float)[:3,3]
    ray = P[:,:3].T @ np.linalg.solve(K, np.r_[pixel,1.])
    denominator = ray @ normal
    if abs(denominator) < 1e-9:
        raise ValueError("anchor ray parallel to plane")
    distance = (np.asarray(point)-origin) @ normal / denominator
    if distance <= 0:
        raise ValueError("anchor behind camera")
    return origin + distance*ray


def box_vertices(center_xy, dimensions, lift=0.):
    d = np.asarray(dimensions, float)
    xy = np.asarray(center_xy, float)
    if d.shape != (3,) or xy.shape != (2,) or not np.isfinite(d).all() or not np.isfinite(xy).all():
        raise ValueError("finite XY and three dimensions required")
    if np.any(d <= 0) or not math.isfinite(lift):
        raise ValueError("positive dimensions and finite lift required")
    x,y = d[:2]/2
    bottom = np.array([[-x,-y,lift],[x,-y,lift],[x,y,lift],[-x,y,lift]])
    bottom[:,:2] += xy
    return np.r_[bottom,bottom + [0,0,d[2]]]


def geometry_checks(vertices, dimensions, tol=1e-5):
    v = np.asarray(vertices, float)
    if v.shape != (8,3) or not np.isfinite(v).all():
        return {"finite_vertices": False}
    return {"finite_vertices": True, "base_on_z0": bool(np.max(abs(v[:4,2])) <= tol),
            "no_penetration": bool(v[:,2].min() >= -tol),
            "dimensions_match": bool(np.max(abs(np.ptp(v,axis=0)-dimensions)) <= tol)}


def contact_transfer(reference_pixels, predicted_pixels, match_row):
    """Compare base corners to H from independent observed planar correspondences.

    H is never fitted to the proposed box or plane. Convex-hull extrapolation is
    reported and cannot produce a supported contact verdict.
    """
    matches = match_row.get("matches", [])
    if len(matches) < 12:
        return {"passed": False, "reason": "insufficient independent correspondences"}
    a = np.float64([m["a"] for m in matches])
    b = np.float64([m["b"] for m in matches])
    H,_ = cv2.findHomography(a,b,0)
    if H is None or not np.isfinite(H).all():
        return {"passed": False, "reason": "degenerate independent H"}
    p = cv2.perspectiveTransform(np.float64(reference_pixels).reshape(-1,1,2), H).reshape(-1,2)
    error = np.linalg.norm(p-np.asarray(predicted_pixels),axis=1)
    hull = cv2.convexHull(a.astype(np.float32))
    inside = [cv2.pointPolygonTest(hull, tuple(map(float,xy)), False) >= 0 for xy in reference_pixels]
    supported = all(inside)
    return {"passed": bool(supported and np.median(error)<=3 and np.percentile(error,95)<=8),
            "supported": supported, "supported_corner_count": sum(inside),
            "median_px": float(np.median(error)), "p95_px": float(np.percentile(error,95)),
            "independent_projection": p.tolist(), "correspondences": len(matches),
            "frame": match_row["frame"], "reference_frame": match_row["reference_frame"]}


def project_world(vertices, recon_to_world, pose, K):
    inverse = np.linalg.inv(recon_to_world)
    world = np.c_[vertices,np.ones(len(vertices))] @ inverse.T
    return project(world[:,:3]/world[:,3:],pose,K)


def review_status(technical_passed, contacts, render_passed):
    # The source footage has no observed known-height object. Never infer an
    # external height verdict from a self-rendered virtual proxy.
    ready = bool(technical_passed and render_passed and contacts and all(r["passed"] for r in contacts))
    return {"status": "review_ready" if ready else "needs_revision",
            "technical_passed": bool(technical_passed),
            "contact_observations_passed": bool(contacts and all(r["passed"] for r in contacts)),
            "render_passed": bool(render_passed),
            "height_validation": "needs_external_reference",
            "lighting_match": "unverified_diagnostic_light",
            "occlusion_validation": "needs_scene_occluders",
            "production_ready": False}
