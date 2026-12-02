"""Pure, bounded anchor quotas; no Blender dependency."""
def anchor_quotas(max_tracks, anchor_count):
    """Distribute a positive global cap exactly; earlier anchors get remainder."""
    if isinstance(max_tracks, bool) or isinstance(anchor_count, bool):
        raise ValueError('integer budget and anchor count required')
    if int(max_tracks) != max_tracks or int(anchor_count) != anchor_count or max_tracks < 1 or anchor_count < 1:
        raise ValueError('positive integer budget and anchor count required')
    q, r = divmod(int(max_tracks), int(anchor_count))
    return [q + (i < r) for i in range(int(anchor_count))]


def seed_limit(mode, max_tracks, anchor_count, index, before):
    """None is unlimited; balanced quotas never borrow from another anchor."""
    if mode not in ('legacy', 'balanced'):
        raise ValueError('unknown seed budget mode')
    if max_tracks == 0:
        return None
    if mode == 'balanced':
        return anchor_quotas(max_tracks, anchor_count)[index]
    # Preserve old overshoot semantics only for explicitly retained legacy mode.
    return max(1, max_tracks - before)
