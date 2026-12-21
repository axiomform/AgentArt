"""Symmetric T-pose with explicit body dimensions in metres."""

from dataclasses import dataclass

from mathutils import Matrix, Vector

from .rigging import FORWARD, SIDES, Skeleton, UP


@dataclass(frozen=True)
class HumanoidProportions:
    height: float
    head_height: float
    head_width: float
    shoulder_width: float
    waist_width: float
    belt_height: float
    knee_height: float
    foot_spacing: float
    upper_arm: float
    forearm: float
    palm: float

    def __post_init__(self):
        if not 0 < self.head_height < self.height:
            raise ValueError(f"Invalid head height: {self}")
        if not self.ankle(1).y < self.knee_height < self.hip(1).y:
            raise ValueError(f"Expected the knee between the ankle and hip: {self}")
        if not self.belt_height + 0.22 < self.shoulder(1).y:
            raise ValueError(f"Expected the chest below the shoulders: {self}")
        if not 0 < self.waist_width < self.shoulder_width or min(self.head_width, self.foot_spacing) <= 0:
            raise ValueError(f"Invalid humanoid widths: {self}")
        if min(self.upper_arm, self.forearm, self.palm) <= 0:
            raise ValueError(f"Expected positive arm lengths: {self}")

    @property
    def chin(self):
        return self.height - self.head_height

    def shoulder(self, side):
        return Vector((side * self.shoulder_width / 2, self.chin - 0.14, 0))

    def hip(self, side):
        return Vector((side * self.foot_spacing / 2, self.belt_height - 0.08, 0))

    def knee(self, side):
        return Vector((side * self.foot_spacing / 2, self.knee_height, 0))

    def ankle(self, side):
        return Vector((side * self.foot_spacing / 2, 0.15, 0))


class HumanoidSkeleton(Skeleton):
    def __init__(self, body: HumanoidProportions):
        super().__init__()
        hips = UP * body.hip(1).y
        spine = UP * (body.belt_height + 0.045)
        chest = UP * (body.belt_height + 0.22)
        neck = UP * (body.chin - 0.09)
        upper_chest = chest.lerp(neck, 0.5)
        head = UP * (body.chin + 0.015)
        self.add("Root", None, Vector((0, 0, 0)), UP * 0.20)
        self.add("Hips", "Root", hips, spine)
        self.add("Spine", "Hips", spine, chest)
        self.add("Chest", "Spine", chest, upper_chest)
        self.add("UpperChest", "Chest", upper_chest, neck)
        self.add("Neck", "UpperChest", neck, head)
        self.add("Head", "Neck", head, UP * body.height)

        for side, suffix in SIDES:
            hip, knee, ankle = body.hip(side), body.knee(side), body.ankle(side)
            toes = Vector((ankle.x, 0.055, 0.15))
            self.add("UpperLeg" + suffix, "Hips", hip, knee)
            self.add("LowerLeg" + suffix, "UpperLeg" + suffix, knee, ankle)
            self.add("Foot" + suffix, "LowerLeg" + suffix, ankle, toes, -UP)
            self.add("Toes" + suffix, "Foot" + suffix, toes, toes + FORWARD * 0.11, -UP)

            outward = Vector((side, 0, 0))
            shoulder = body.shoulder(side)
            clavicle = UP * shoulder.y + outward * (body.shoulder_width / 8)
            elbow = shoulder + outward * body.upper_arm
            wrist = elbow + outward * body.forearm
            grip = wrist + outward * body.palm
            self.add("Clavicle" + suffix, "UpperChest", clavicle, shoulder)
            self.add("UpperArm" + suffix, "Clavicle" + suffix, shoulder, elbow)
            self.add("LowerArm" + suffix, "UpperArm" + suffix, elbow, wrist)
            self.add("Hand" + suffix, "LowerArm" + suffix, wrist, grip)

    def grip(self, name, suffix):
        # Equipment +Y follows the handle and +Z points out from the wrist.
        bone = "Hand" + suffix
        hand = self.bones[bone]
        local = Matrix(((-1, 0, 0, 0), (0, 0, 1, (hand.tail - hand.head).length),
                        (0, 1, 0, 0), (0, 0, 0, 1)))
        self.socket(name, bone, local)
