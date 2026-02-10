from __future__ import annotations

from jayu.errors import VerificationError
from jayu.perception.vision_fusion import VisionFusion


class VerifyActVerify:
    """Actuation strategy: read state, act, then verify state changed."""

    def __init__(self, vision_fusion: VisionFusion) -> None:
        self._vf = vision_fusion

    def click_with_verification(self, target: str) -> None:
        pre_state = self._vf.get_ax_state(target)

        self._vf.click(target)

        post_state = self._vf.get_ax_state(target)
        if pre_state == post_state:
            raise VerificationError("Action failed")
