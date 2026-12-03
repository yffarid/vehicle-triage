# vehicle-triage

Pydantic model that pairs an **urgency tag** (3 values) with a **fix path** (4 values).

|Urgency tag|Fix path(s)|
|-|-|
|`safety\\\\\\\_urgent`|`car\\\\\\\_inspection\\\\\\\_at\\\\\\\_home`|
|`soon`|`checkup\\\\\\\_arranged`|
|`routine`|`self\\\\\\\_handbook\\\\\\\_utilised`, `service\\\\\\\_if\\\\\\\_issue\\\\\\\_persisting`|

**Hidden rule:** if the fault code is one of the safety codes (ABS, brakes,
stability control/ESP, steering/EPAS) *or* the text mentions brake, warning
light, pedals, ABS, steering wheel locking, grinds, skid(s/ding), etc., the
result is always `safety\\\\\\\_urgent`, overriding any other tag.

```python
from vehicle\\\\\\\_triage import TriageResult

TriageResult.triage(code="ESP\\\\\\\_w003", urgency\\\\\\\_tag="routine")
# -> urgency\\\\\\\_tag=safety\\\\\\\_urgent fix\\\\\\\_path=car\\\\\\\_inspection\\\\\\\_at\\\\\\\_home
```

## Setup

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\\\\\\\Scripts\\\\\\\\activate
pip install -e ".\\\\\\\[dev]"
pytest
```

