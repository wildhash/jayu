# Jayu v2

Cross-platform UI automation primitives based on OS Accessibility APIs.

This repo focuses on **perception** (reading the Accessibility tree), **actuation** (invoking actions like click), and **verification** (confirming actions had an effect).

## Quickstart

1. Install (pick your platform extra):

```bash
pip install -e '.[windows]'
# or
pip install -e '.[macos]'
```

2. Use the core primitives:

```py
from jayu.actuation.verify_act_verify import VerifyActVerify
from jayu.perception.vision_fusion import VisionFusion

vf = VisionFusion()
vav = VerifyActVerify(vf)

vav.click_with_verification("OK")
```

Notes:

- Jayu does **not** use screenshot-based coordinate targeting; element location and actions come from Accessibility APIs.
- Linux is currently unsupported for Accessibility automation in this implementation.
