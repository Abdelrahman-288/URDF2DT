"""Plain-language kinematics conventions shared by result panels."""


def joint_key(chain, symbolic=False):
    joints = [j for j in chain.joints if j.joint_type.value != 'fixed']
    return ', '.join(f'{"q" if symbolic else "J"}{i+1} = {j.name} '
                     f'[{"m" if j.joint_type.value == "prismatic" else "rad"}]'
                     for i, j in enumerate(joints))


def fk_help(reference, target, length_unit, angle_unit):
    return (f'Pose of "{target}" relative to "{reference}" at the current joints. '
            f'Position in {length_unit}; RPY angles use {angle_unit}. '
            'Last column = position. Rounding does not change calculations; JSON keeps full-precision SI values.')


def jacobian_help(reference, target, chain):
    return (f'Velocity of "{target}" origin, relative to "{reference}" axes. '
            'Rows 1–3 linear (m/s), rows 4–6 angular (rad/s), not RPY rates. A moving reference is accounted for.\n'
            'Columns: ' + joint_key(chain) + '.')
