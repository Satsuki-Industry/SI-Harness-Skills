"""Measured rectangular-plane geometry in explicit undistorted pixel coordinates.

Fit frames and held-out surface observations are disjoint. Camera poses themselves
come from the upstream solve; validation is not external camera ground truth.
"""
import math
import cv2
import numpy as np
from types import SimpleNamespace

CV_FROM_BL = np.diag([1.,-1.,-1.,1.])


def refine(fun,x,max_iterations=100):
    """Small damped least-squares with soft-L1 weights; NumPy only (7 unknowns)."""
    x=np.asarray(x,float).copy();damping=1e-3
    def cost(r):return float(np.sum(8*(np.sqrt(1+(r/2)**2)-1)))
    initial=cost(fun(x));best=initial;accepted=0
    for _ in range(max_iterations):
        r=fun(x);weights=(1+(r/2)**2)**(-.25)
        J=np.empty((len(r),len(x)))
        for j in range(len(x)):
            h=1e-5*max(1,abs(x[j]));plus=x.copy();minus=x.copy();plus[j]+=h;minus[j]-=h
            J[:,j]=(fun(plus)-fun(minus))/(2*h)
        A=J*weights[:,None];b=r*weights
        H=A.T@A;gradient=A.T@b
        if np.max(abs(gradient))<1e-7:break
        try:step=np.linalg.solve(H+damping*np.diag(np.maximum(np.diag(H),1e-8)),-gradient)
        except np.linalg.LinAlgError:break
        if len(x)==7 and abs(step[-1])>.3:step*=.3/abs(step[-1])
        trial=x+step;new=cost(fun(trial))
        if new<best:
            improvement=best-new;x=trial;best=new;accepted+=1;damping=max(1e-9,damping/3)
            if np.linalg.norm(step)<1e-8 or improvement<1e-9:break
        else:damping=min(damping*10,1e12)
        if damping>=1e12:break
    return SimpleNamespace(x=x,success=bool(np.isfinite(best) and (accepted>0 or initial<1e-6)))


def intrinsics(camera, size):
    if camera["model"] != "POLYNOMIAL" or abs(camera["pixel_aspect"]-1)>1e-6:
        raise ValueError("only POLYNOMIAL with square tracking pixels is supported")
    f = camera["f_px"]
    cx, cy_bottom = camera["principal_bottom_left_px"]
    K = np.array([[f,0,cx],[0,f,size[1]-cy_bottom],[0,0,1]],float)
    k1,k2,k3 = camera["k"]
    dist = np.array([k1,k2,0,0,k3],float)
    if not np.isfinite(K).all() or not np.isfinite(dist).all() or f<=0:
        raise ValueError("invalid camera intrinsics")
    return K,dist


def projection(cam2recon):
    return (CV_FROM_BL @ np.linalg.inv(np.asarray(cam2recon,float)))[:3]


def project(points, pose, K, dist=None):
    X = np.atleast_2d(points)
    P = projection(pose)
    local = X @ P[:,:3].T + P[:,3]
    if np.any(local[:,2] <= 1e-8):
        raise ValueError("geometry behind camera")
    if dist is not None:
        px,_ = cv2.projectPoints(local,np.zeros(3),np.zeros(3),K,dist)
        return px.reshape(-1,2)
    px = local @ K.T
    return px[:,:2]/px[:,2:]


def camera_projection_check(data, K, dist):
    residuals=[]
    for t in data["tracks"]:
        for f,xy in t["observations"].items():
            if f not in data["frames"]:
                continue
            try:
                pred=project([t["point"]],data["frames"][f]["cam2recon"],K,dist)[0]
                residuals.append(float(np.linalg.norm(pred-xy)))
            except ValueError:
                continue
    if len(residuals)<20:
        raise ValueError("insufficient observations to validate camera coordinate convention")
    result={"n":len(residuals),"median_px":float(np.median(residuals)),
            "p95_px":float(np.percentile(residuals,95))}
    result["passed"]=result["median_px"]<=3 and result["p95_px"]<=10
    return result


def line_h(line):
    p=np.asarray(line,float).reshape(2,2)
    l=np.cross(np.r_[p[0],1],np.r_[p[1],1])
    if np.linalg.norm(l[:2])<1e-8:
        raise ValueError("zero length edge")
    return l/np.linalg.norm(l[:2])


def intersect(a,b):
    v=np.cross(line_h(a),line_h(b))
    if abs(v[2])<1e-8:
        raise ValueError("parallel side/corner edges")
    return v[:2]/v[2]


def seed_normal(found,K,pose):
    far=line_h(found["far"]["line"])
    vp=np.cross(line_h(found["left"]["line"]),line_h(found["right"]["line"]))
    depth=np.linalg.inv(K)@vp;depth/=np.linalg.norm(depth)
    pi=K.T@far
    n=pi-depth*np.dot(depth,pi)
    if np.linalg.norm(n)<1e-8:
        raise ValueError("edge geometry has no plane normal")
    n/=np.linalg.norm(n)
    return projection(pose)[:,:3].T@n


def triangulate(observations, frames, K):
    rows=[];rays=[]
    invK=np.linalg.inv(K)
    for f,xy in observations:
        P=projection(frames[str(f)]["cam2recon"])
        x,y,_=invK@np.r_[xy,1]
        rows += [x*P[2]-P[0],y*P[2]-P[1]]
        ray=P[:,:3].T @ np.array([x,y,1.]);rays.append(ray/np.linalg.norm(ray))
    parallax=max(math.degrees(math.acos(float(np.clip(a@b,-1,1)))) for a in rays for b in rays)
    if parallax<0.1:
        raise ValueError("insufficient corner parallax (<0.1 degree)")
    _,_,V=np.linalg.svd(rows)
    if abs(V[-1,3])<1e-10:
        raise ValueError("corner at infinity")
    return V[-1,:3]/V[-1,3],parallax


def predicted_lines(A,B,n,pose,K):
    P=projection(pose)
    ah=K@(P[:,:3]@A+P[:,3]);bh=K@(P[:,:3]@B+P[:,3])
    if min(ah[2],bh[2])<=0:
        raise ValueError("far corners behind camera")
    d=np.cross(n,B-A);d/=np.linalg.norm(d)
    vanish=K@(P[:,:3]@d)
    result={"far":np.cross(ah,bh),"left":np.cross(ah,vanish),"right":np.cross(bh,vanish)}
    for name,l in result.items():
        if np.linalg.norm(l[:2])<1e-9:
            raise ValueError("degenerate projected edge")
        result[name]=l/np.linalg.norm(l[:2])
    return result


def edge_residuals(A,B,n,measurement,frames,K):
    lines=predicted_lines(A,B,n,frames[str(measurement["frame"])]["cam2recon"],K)
    residual=[]
    for name in ("far","left","right"):
        pts=np.asarray(measurement["found"][name]["line"]).reshape(2,2)
        # Sample observed support, not just the algebraically constructed vanishing point.
        for t in np.linspace(0,1,5):
            p=pts[0]*(1-t)+pts[1]*t
            residual.append(float(lines[name]@np.r_[p,1]))
    return residual


def fit_surface(measurements,data,K,patch_fits=None):
    fit=[m for m in measurements if m["role"]=="fit"]
    hold=[m for m in measurements if m["role"]=="holdout"]
    if len(fit)<3 or len(hold)<2:
        raise ValueError("need >=3 fit frames and >=2 disjoint held-out edge frames")
    ids=[m["frame"] for m in measurements]
    if len(ids)!=len(set(ids)):
        raise ValueError("duplicate or overlapping fit/holdout frame")
    corners={"left":[],"right":[]};normals=[]
    for m in fit:
        found=m["found"]
        for side in corners:
            corners[side].append((m["frame"],intersect(found["far"]["line"],found[side]["line"])))
        n=seed_normal(found,K,data["frames"][str(m["frame"])]["cam2recon"])
        if normals and n@normals[0]<0:n=-n
        normals.append(n)
    A,pa=triangulate(corners["left"],data["frames"],K)
    B,pb=triangulate(corners["right"],data["frames"],K)
    seed=np.mean(normals,axis=0);seed/=np.linalg.norm(seed)
    patch_fits=patch_fits or []
    for p in patch_fits:
        if p["frame"] not in [m["frame"] for m in fit] or p["reference_frame"] not in [m["frame"] for m in fit]:
            raise ValueError("held-out frames cannot enter the fit objective")
    extra_count=sum(2*len(p["a"]) for p in patch_fits)

    def unpack(x):
        a,b=x[:3],x[3:6]
        far=(b-a)/max(np.linalg.norm(b-a),1e-10)
        u=seed-far*(seed@far);u/=max(np.linalg.norm(u),1e-10)
        v=np.cross(far,u)
        n=u*np.cos(x[6])+v*np.sin(x[6])
        return a,b,n

    def residual(x):
        a,b,n=unpack(x)
        try:
            errors=[e for m in fit for e in edge_residuals(a,b,n,m,data["frames"],K)]
            for patch in patch_fits:
                predicted=plane_transfer(np.asarray(patch["a"]),data["frames"][str(patch["reference_frame"])]["cam2recon"],
                                         data["frames"][str(patch["frame"])]["cam2recon"],n,(a+b)/2,K)
                errors.extend((predicted-np.asarray(patch["b"])).ravel().tolist())
            return np.array(errors)
        except ValueError:
            return np.full(15*len(fit)+extra_count,1e5)
    x=np.r_[A,B,0.]
    result=refine(residual,x)
    A,B,n=unpack(result.x)
    center=(A+B)/2
    first_pose=np.asarray(data["frames"][str(fit[0]["frame"])]["cam2recon"])
    if n@(first_pose[:3,3]-center)<0:n=-n
    rows=[]
    for m in measurements:
        e=np.abs(edge_residuals(A,B,n,m,data["frames"],K))
        rows.append({"frame":m["frame"],"role":m["role"],"median_px":float(np.median(e)),
                     "p95_px":float(np.percentile(e,95)),"max_px":float(e.max())})
    good=all(row["median_px"]<=3 and row["p95_px"]<=8 for row in rows)
    return {"n_recon":n.tolist(),"plane_through_point_recon":center.tolist(),
            "far_corners_recon":[A.tolist(),B.tolist()],"width_recon":float(np.linalg.norm(B-A)),
            "corner_parallax_deg":[pa,pb],"optimizer_success":bool(result.success),
            "fit_patch_point_count":extra_count//2,
            "edge_validation":rows,"edges_passed":good and bool(result.success),
            "fit_frames":[m["frame"] for m in fit],"holdout_frames":[m["frame"] for m in hold]}


def plane_transfer(points,ref_pose,target_pose,n,point,K):
    P=projection(ref_pose);center=np.asarray(ref_pose)[:3,3]
    rays=(np.linalg.inv(K)@np.c_[points,np.ones(len(points))].T).T @ P[:,:3]
    den=rays@np.asarray(n)
    if np.any(abs(den)<1e-9):raise ValueError("ray parallel to plane")
    t=((np.asarray(point)-center)@n)/den
    if np.any(t<=0):raise ValueError("ray hits plane behind camera")
    world=center+rays*t[:,None]
    return project(world,target_pose,K)


def fit_planar_patch(seed,patch_fits,measurements,data,K):
    """Fit plane n·X=d directly from fit-frame correspondences, not rail heights."""
    if len(patch_fits)<2:raise ValueError("planar patch needs >=2 fit frame pairs")
    fit_ids=set(seed["fit_frames"])
    if any(p["frame"] not in fit_ids or p["reference_frame"] not in fit_ids for p in patch_fits):
        raise ValueError("held-out observation leaked into plane fit")
    n=np.array(seed["n_recon"]);point=np.array(seed["plane_through_point_recon"])
    q0=n/float(n@point)
    count=sum(2*len(p["a"]) for p in patch_fits)
    def residual(q):
        if q@q<1e-12:return np.full(count,1e5)
        try:
            return np.concatenate([(plane_transfer(np.asarray(p["a"]),
                data["frames"][str(p["reference_frame"])]["cam2recon"],
                data["frames"][str(p["frame"])]["cam2recon"],q,q/(q@q),K)-p["b"]).ravel() for p in patch_fits])
        except ValueError:return np.full(count,1e5)
    refined=refine(residual,q0)
    q=refined.x;n=q/np.linalg.norm(q)
    m=next(m for m in measurements if m["role"]=="fit")
    pose=np.array(data["frames"][str(m["frame"])]["cam2recon"])
    P=projection(pose);center=pose[:3,3];corners=[]
    for side in ("left","right"):
        xy=intersect(m["found"]["far"]["line"],m["found"][side]["line"])
        ray=P[:,:3].T@np.linalg.solve(K,np.r_[xy,1])
        distance=(1-q@center)/(q@ray)
        if distance<=0:raise ValueError("fitted plane lies behind camera")
        corners.append(center+distance*ray)
    A,B=corners;point=(A+B)/2
    if n@(center-point)<0:n=-n
    errors=abs(residual(q));med=float(np.median(errors));p95=float(np.percentile(errors,95))
    J=np.column_stack([(residual(q+np.eye(3)[j]*1e-5)-residual(q-np.eye(3)[j]*1e-5))/2e-5 for j in range(3)])
    sv=np.linalg.svd(J,compute_uv=False);condition=float(sv[0]/max(sv[-1],1e-12))
    result=dict(seed,n_recon=n.tolist(),plane_through_point_recon=point.tolist(),
                far_corners_recon=[A.tolist(),B.tolist()],width_recon=float(np.linalg.norm(B-A)),
                geometry_method="planar_patch",fit_patch_point_count=count//2,
                patch_fit_optimizer_success=bool(refined.success),
                patch_fit_residual={"median_px":med,"p95_px":p95,"condition":condition},
                patch_fit_passed=bool(refined.success and med<=3 and p95<=8 and condition<1e4))
    result["edge_validation"]=[dict(frame=m["frame"],role=m["role"],
        median_px=float(np.median(abs(np.array(edge_residuals(A,B,n,m,data["frames"],K))))),
        p95_px=float(np.percentile(abs(np.array(edge_residuals(A,B,n,m,data["frames"],K))),95))) for m in measurements]
    return result


def patch_validation(ref_img,target_img,ref_roi,target_roi,ref_pose,target_pose,surface,K):
    def mask(img,roi):
        m=np.zeros(img.shape[:2],np.uint8)
        x0,y0,x1,y1=map(int,roi);m[y0:y1,x0:x1]=255
        return m
    sift=cv2.SIFT_create(nfeatures=2500)
    ka,da=sift.detectAndCompute(ref_img,mask(ref_img,ref_roi))
    kb,db=sift.detectAndCompute(target_img,mask(target_img,target_roi))
    if da is None or db is None or len(db)<2:return {"passed":False,"error":"too few SIFT features"}
    pairs=cv2.BFMatcher().knnMatch(da,db,k=2)
    good=[a for a,b in pairs if a.distance<0.7*b.distance]
    if len(good)<12:return {"passed":False,"error":"too few independent correspondences","n":len(good)}
    pa=np.float32([ka[m.queryIdx].pt for m in good]);pb=np.float32([kb[m.trainIdx].pt for m in good])
    # This estimator selects robust correspondences without using the proposed plane.
    _,inliers=cv2.findHomography(pa,pb,cv2.RANSAC,3.,maxIters=3000,confidence=.995)
    if inliers is None:return {"passed":False,"error":"independent H failed"}
    keep=inliers.ravel().astype(bool);pa,pb=pa[keep],pb[keep]
    if len(pa)<12:return {"passed":False,"error":"too few robust matches","n":len(pa)}
    pred=plane_transfer(pa,ref_pose,target_pose,np.array(surface["n_recon"]),
                        np.array(surface["plane_through_point_recon"]),K)
    error=np.linalg.norm(pred-pb,axis=1)
    area=cv2.contourArea(cv2.convexHull(pa))
    roi_area=(ref_roi[2]-ref_roi[0])*(ref_roi[3]-ref_roi[1])
    spread=float(area/max(1,roi_area))
    return {"n":len(pa),"median_px":float(np.median(error)),"p95_px":float(np.percentile(error,95)),
            "spread_fraction":spread,"passed":bool(np.median(error)<=3 and np.percentile(error,95)<=8 and spread>=.1),
            "matches":[{"a":a.tolist(),"b":b.tolist(),"prediction":p.tolist(),"error_px":float(e)}
                       for a,b,p,e in zip(pa,pb,pred,error)]}


def surface_passed(result):
    """Recompute acceptance from stored measurements; a changed boolean is insufficient."""
    try:
        fit=result["fit_frames"];hold=result["holdout_frames"]
        if len(fit)<3 or len(hold)<2 or len(set(fit+hold))!=len(fit+hold):return False
        if not math.isfinite(result["width_recon"]) or result["width_recon"]<=0:return False
        normal=np.asarray(result["n_recon"],float);point=np.asarray(result["plane_through_point_recon"],float)
        corners=np.asarray(result["far_corners_recon"],float)
        if normal.shape!=(3,) or point.shape!=(3,) or corners.shape!=(2,3):return False
        if not all(np.isfinite(v).all() for v in (normal,point,corners)):return False
        if abs(np.linalg.norm(normal)-1)>1e-5:return False
        if np.max(abs((corners-point)@normal))>1e-5*max(1,result["width_recon"]):return False
        if abs(np.linalg.norm(corners[1]-corners[0])-result["width_recon"])>1e-5*max(1,result["width_recon"]):return False
        edges=result["edge_validation"]
        if sorted(r["frame"] for r in edges)!=sorted(fit+hold):return False
        if any(r["role"]!=("fit" if r["frame"] in fit else "holdout") for r in edges):return False
        if result["geometry_method"]=="planar_patch":
            metrics=result["patch_fit_residual"]
            if not result.get("patch_fit_optimizer_success"):return False
            if not (0<=metrics["median_px"]<=3 and 0<=metrics["p95_px"]<=8 and 0<metrics["condition"]<1e4):return False
            if len(result["patch_validation"])<2:return False
        elif result["geometry_method"]=="rectangular_plane":
            if not result["optimizer_success"]:return False
            if any(not (0<=r["median_px"]<=3 and 0<=r["p95_px"]<=8) for r in edges):return False
        else:return False
        ids=[]
        for row in result["patch_validation"]:
            ids.append(row["frame"])
            if row["frame"] in fit or row["reference_frame"] not in fit:return False
            if not (row["n"]>=12 and row["spread_fraction"]>=.1 and
                    0<=row["median_px"]<=3 and 0<=row["p95_px"]<=8):return False
        return len(ids)==len(set(ids)) and (result["geometry_method"]!="planar_patch" or set(hold)<=set(ids))
    except (KeyError,TypeError,ValueError):return False
