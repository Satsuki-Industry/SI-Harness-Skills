# -*- coding: utf-8 -*-
"""跟踪解算的**平面拟合**共享模块 —— 只此一处，别在别的脚本里再抄一份。

为什么需要它
------------
"从 bundle 点拟合一张平面"这件事在 `diag_track_coverage.py` / `export_plane_cam.py` /
`orient_world_axis.py` / `setup_solver_camera.py` 里都要用。
同一个数值例程抄四份 = 迟早漂移（skill 自己的规则 10：同一事实只写一处）。
而且这套 PCA 有**两个极易踩的坑**，集中在一处才好一次讲清：

⚠️ 坑 1：**法向的符号是任意的**。PCA 的第三主轴取 +n 还是 −n 取决于特征向量的数值符号，
   没有任何几何含义。**必须由调用方按语义定符号**：
   · 「地面朝上」⇒ 让法向指向相机那一侧（`orient_world_axis.py` 用）；
   · 「平面朝外」⇒ 让法向背离原点（`export_plane_cam.py` 用）。
   实测踩过：自检里漏了归一符号，得到"全世界都对、却报 180°"的**假失败**。
⚠️ 坑 2：点云**不共面**时，这个"法向"是第二主轴方向上的最小方差方向，
   把它当"地面法向"会得到一张**斜的**地面。所以一定要看 `planarity_ratio`
   （平面残差 ÷ 第二主轴跨度）：~1% 才是一张平面；既有地面又有墙时**必须只喂地面的点**。
"""

from mathutils import Vector

# 超过这个比例就认为"不是一张平面"，别拿它定义上方向
PLANARITY_MAX = 0.05


def pca_directions(cov):
    """3x3 协方差 → 三个主方向（幂迭代 + 正交补，不依赖 numpy）。"""
    def mv(m, v):
        return Vector((sum(m[i][j] * v[j] for j in range(3)) for i in range(3)))

    v = Vector((1.0, 0.3, 0.7)).normalized()
    for _ in range(300):
        v = mv(cov, v)
        if v.length < 1e-30:
            break
        v.normalize()
    e1 = v
    c2 = [[cov[i][j] - e1[i] * sum(e1[k] * cov[k][j] for k in range(3)) for j in range(3)]
          for i in range(3)]
    u = Vector((0.7, -0.2, 0.5)).normalized()
    u = (u - e1 * u.dot(e1)).normalized()
    for _ in range(300):
        u = mv(c2, u)
        if u.length < 1e-30:
            break
        u.normalize()
    e2 = (u - e1 * u.dot(e1)).normalized()
    return e1, e2, e1.cross(e2).normalized()


def covariance(points, center):
    cov = [[0.0] * 3 for _ in range(3)]
    for p in points:
        d = p - center
        for i in range(3):
            for j in range(3):
                cov[i][j] += d[i] * d[j]
    n = len(points)
    return [[cov[i][j] / n for j in range(3)] for i in range(3)]


def fit_plane(points, to_world=None):
    """从 3D 点拟合平面。

    points   : 可迭代的 `Vector`（一般是 `t.bundle`）
    to_world : 可选，`p -> Vector` 的映射（把点搬到世界空间再拟合）。
               ⚠️ 不传就是**原坐标系**（recon）；定向之后两者不同，别混。

    返回 dict：
      normal          单位法向（**符号任意**，见模块头 ⚠️ 坑 1）
      centroid        点云质心
      rms             到平面的 RMS 距离
      planarity_ratio rms ÷ 第二主轴跨度 —— **小才是平面**（见坑 2）
      extents         [第一, 第二, 第三] 主轴跨度
      n_points
    点数不足 4 时返回 None。
    """
    pts = [Vector(p) for p in points]
    if len(pts) < 4:
        return None
    wp = [to_world(p) for p in pts] if to_world else pts
    c = sum(wp, Vector((0, 0, 0))) / len(wp)
    cov = covariance(wp, c)
    e1, e2, e3 = pca_directions(cov)

    def extent(e):
        vals = [(p - c).dot(e) for p in wp]
        return max(vals) - min(vals)

    ex = [extent(e1), extent(e2), extent(e3)]
    rms = (sum(((p - c).dot(e3)) ** 2 for p in wp) / len(wp)) ** 0.5
    return {
        "normal": e3.normalized(),
        "centroid": c,
        "rms": rms,
        "planarity_ratio": rms / max(1e-12, ex[1]),
        "extents": ex,
        "n_points": len(wp),
    }


def bundle_points(tracking_object, only_selected=False):
    """取跟踪 object 的 bundle 点（`only_selected` 时只要选中的轨迹）。"""
    out = []
    for t in tracking_object.tracks:
        if not t.has_bundle:
            continue
        if only_selected and not t.select:
            continue
        out.append(Vector(t.bundle))
    return out
