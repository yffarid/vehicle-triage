# vehicle-triage

Pydantic model that pairs an **urgency tag** (3 values) with a **fix path** (4 values).

| Urgency tag     | Fix path(s)                                              |
|-----------------|----------------------------------------------------------|
| `safety_urgent` | `car_inspection_at_home`                                 |
| `soon`          | `checkup_arranged`                                       |
| `routine`       | `self_handbook_utilised`, `service_if_issue_persisting`  |

**Hidden rule:** if the fault code is one of the safety codes (ABS, brakes,
stability control/ESP, steering/EPAS) *or* the text mentions brake, warning
light, pedals, ABS, steering wheel locking, grinds, skid(s/ding), etc., the
result is always `safety_urgent`, overriding any other tag.

```python
from vehicle_triage import TriageResult

TriageResult.triage(code="ESP_w003", urgency_tag="routine")
# -> urgency_tag=safety_urgent fix_path=car_inspection_at_home
```

## Setup
```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```
## Original request

> I need you to create a Pydantic model that holds the urgency tag and fix path, with the tag limited to three values and the fix path limited to four. Create everything in a new Python repo, so the files don't land in some other project.
>
> 1. Urgency tag : safety_urgent, soon, and routine. (last 2 fix paths are for routine)
>
> 1. Safety codes: 1. ABS: ABS_w002
> 2. Brakes: BRK_w003 and BRK_a001
> 3. Stability control: ESP_w003 (ESP is the system that stops the car sliding sideways)
> 4. Steering: EPAS_w202 and EPAS_a191 (EPAS is the power steering)
>
> 1. Fix path: car_inspection_at_home, checkup_arranged, self_handbook_utilised, service_if_issue_persisting
>
> 1. HIDDEN RULE: If code is in safety codes OR text has these words: brake, warning light, pedals, ABS, steering wheel locking, grinds, skidding, skids etc. ----> safe_urgent and overrides other any other tag

## What I changed

The keyword list in the hidden rule is wider than the words quoted above: I added variants such as "brakes/braking", "warning lights", "pedal", "grinding", "skid/skidded", and match whole words only, so "absolutely" doesn't trigger "ABS". The patterns live in `SAFETY_KEYWORD_PATTERNS` in `src/vehicle_triage/rules.py`.

## Claude code for tagging and sorting messages

> For this file, "C:\Users\yffar\OneDrive\Desktop\vehicle-triage\vehicle-triage\data\Overnight Fault Message Batch (16 November 2026).csv", I need you to classify all the data in the spreadsheet and tag each row as safety_urgent, soon, routine and for the fix paths for each of them, car_inspection_at_home, checkup_arranged, self_handbook_utilised, service_if_issue_persisting, with the last two belonging to routine. Additionally, For cut-off note, give a 'needs review' flag and attempt to follow up with the owner of the car to find out the complete issue, then classify as safety_urgent, soon or routine. Also, If code is in safety codes OR text has these words: brake, warning light, pedals, ABS, steering wheel locking, brakes grinding, skidding, skids etc. ----> safety_urgent and overrides other any other tag. Ensure to read the tone and the context of the message to correctly classify each message. You must name the file where all the messages have been categorized as 'categorized overnight messages' and save the file as an Excel spreadsheet and the format of the  spreadsheet inside must be: message_id, urgency_tag, fix_path for every row.

## Changes made
> fixed the safe_urgent typo so it reads safety_urgent.
> swapped "grinds" for "brakes grinding" so the wiper grind in MSG-10001 stays at soon.

## Updated claude code for tagging and sorting messages
> For the file:

C:\Users\yffar\OneDrive\Desktop\vehicle-triage\vehicle-triage\data\Overnight Fault Message Batch (16 November 2026).csv

Classify every message and assign:

1. urgency_tag
   - safety_urgent
   - soon
   - routine

2. fix_path
   - car_inspection_at_home
   - checkup_arranged
   - self_handbook_utilised
   - service_if_issue_persisting

Rules for fix_path:
- self_handbook_utilised and service_if_issue_persisting should only be used for messages classified as routine.

Urgency Classification Rules

Safety Urgent (highest priority, overrides all other tags):
- If the fault code is listed in the safety codes.
- If the message contains or clearly refers to:
  - brake / brakes
  - warning light
  - pedals
  - ABS
  - steering wheel locking
  - brakes grinding
  - skidding / skids
  - any other clear braking or steering safety risk
- safety_urgent must override any other possible classification.

Soon:
- Not an immediate brake or steering safety risk.
- Affects daily vehicle usability or could worsen if left unresolved.
- Examples:
  - charging problems
  - wiper or visibility issues
  - heating faults
  - owner requesting a service slot within the next few days

Routine:
- Minor issues that can reasonably wait.
- Examples:
  - settings/configuration questions
  - app-related questions
  - cosmetic noises
  - other low-priority concerns

Context and Tone
- Read the full message carefully.
- Use both the wording and overall context/tone to determine the correct urgency classification.

Cut-Off Notes
- If a message is marked as a cut-off note or lacks sufficient information:
  - flag it as needs review
  - attempt owner follow-up to obtain the complete issue details
  - based on the available information, still assign the best-fit urgency_tag (safety_urgent, soon, or routine)

Output Requirements
- Create a new Excel spreadsheet named:
  categorized overnight messages.xlsx

- The output spreadsheet must contain exactly these columns:
  - message_id
  - urgency_tag
  - fix_path

- Include one categorized row for every message in the source file.

## Further changes made
>  The soon and routine definitions with examples are the big change. A description has been added so that it is more clear to accurately classify a message as safety_urgent, soon and routine
> The cut-off rule now says to still assign a best-fit tag
> The brake override is written as a clear list, with "brakes grinding" kept from the last version.

## Slot booking rules
> Prompt used: Read all columns from:
"C:\Users\yffar\OneDrive\Desktop\vehicle-triage\vehicle-triage\categorized overnight messages\categorized overnight messages.xlsx"
and use the message details, urgency_tag, and fix_path to assign service appointments from:
"C:\Users\yffar\OneDrive\Desktop\vehicle-triage\vehicle-triage\service slots\Open Service Slots, Week of 16-21 November 2026.csv"
Scheduling rules:
- All messages tagged safety_urgent must be scheduled first, starting in the first two hours of Monday, 16 November 2026.
- If there are more safety_urgent cases than available slots during that period, overflow them to Tuesday and then Wednesday.
- Messages tagged soon must be scheduled before any routine messages.
- The fix_path must be matched to the appropriate slot type.
- Up to 2–3 quick routine appointments may share the same slot where appropriate.
- The booking tool should be called once per message.
Generate an Excel file containing bookings for all 300 messages and return it for review.
Output requirements:
- File name: service slots schedule.xlsx
- Include the following columns:
  - message_id
  - owner_name
  - message
  - slot_id
  - slot_timing
  - service_date
- Ensure every booking can be traced using the message_id and slot_id columns.
- Do not write results back into the original categorized overnight messages file. Create a separate output file only.

> Safety check prompt (Hannah):I have two files:

1. Messages file: Overnight_Fault_Message_Batch__16_November_2026_.csv
   Relevant columns: message_id, hand_checked, hand_checked_safety_fault
2. Schedule file: service slots schedule.xlsx (sheet "Schedule")
   Relevant columns: message_id, urgency_tag (safety_urgent, soon or routine)

Hannah hand-checked 60 messages. For each one she set hand_checked to TRUE
and set hand_checked_safety_fault to TRUE or FALSE depending on whether it
is a real safety fault. Her answer is the ground truth.

Please do the following:

1. From the messages file, keep only the rows where hand_checked is TRUE.
   Confirm there are exactly 60 and tell me if there aren't.
2. Match each of those rows to the schedule by message_id. Report any
   message_id that has no match, and don't silently drop it.
3. For each matched row, compare my tag with Hannah's answer:
   - My safety call = (urgency_tag == "safety_urgent")
   - Her call = hand_checked_safety_fault
   A match is when the two agree. A miss is when they disagree.
4. Produce a short report with:
   - How many of the 60 match, and the percentage.
   - A DANGEROUS MISSES table listed separately and first: rows where
     Hannah says TRUE but my urgency_tag is "soon" or "routine".
     Columns: message_id, my urgency_tag, Hannah's answer.
   - An OTHER MISSES table: rows where Hannah says FALSE but my tag is
     safety_urgent (over-escalated). Same columns.
   - If a table is empty, say so explicitly.

> Scheduling Rules:
- Do not modify either input file. Write the report to a new file named
  hand_check_comparison.xlsx, and also print a summary in the terminal.
- Use message_id as the only join key.
- Show your counts with a quick check, for example that
  matches + dangerous misses + other misses = 60.
>Scheduling rules in plain words
Safety urgent first. Every safety_urgent message is booked before anything else. Each takes the earliest open mobile or service bay slot, starting at 07:00 on Monday 16 Nov, so the first slots of each day are used first.
Overflow. When Monday runs out, cases roll to Tuesday and then Wednesday. Mobile is preferred over a bay at the same start time. Result: 32 on Monday, 46 on Tuesday, 27 on Wednesday.
Soon before routine. All soon messages are booked after the safety cases and before any routine message.
Sharing. Only routine messages share slots, 2 per slot, or 3 where capacity requires. Safety and soon cases get one slot each.
Cut-off messages (12 rows, highlighted yellow) are booked normally, but their tags are provisional until the owners reply.

Change from the original brief: the rule was first two hours of Monday only. It became the first three hours of every day (the "or whatever the schedule is" instruction). That wasn't enough for 105 cases, so the earliest-slot approach above was used.

> Fix_path to slot_type mapping:
car_inspection_at_home → mobile_service_visit
Falls back to service_center_bay when mobile slots run out.
105 messages: 28 in mobile slots, 77 in service bays.
checkup_arranged → service_center_bay
83 messages.
service_if_issue_persisting → remote_ota_or_diagnostic
This is the fix path that uses remote_ota_or_diagnostic.
The idea is to diagnose remotely first and escalate only if the issue continues.
87 messages, 2–3 sharing each slot.
self_handbook_utilised → support_callback
25 messages, 2 sharing each slot.

## Morning fault queue page
> Build a Streamlit page that reads the classify.py sorting script and my service slots schedule.xlsx, shows a count bar, and lists the queue sorted safety_urgent, then soon, then routine, with the earliest received_at first inside each tag.
> python -m streamlit run app.py
> <img width="693" height="244" alt="image" src="https://github.com/user-attachments/assets/48b14215-aeb1-4133-9fd8-eeeabf1544a7" />
><img width="943" height="148" alt="image" src="https://github.com/user-attachments/assets/62a1b0e4-fc7f-4432-bf8c-98115e083659" />
> MSG-10309 (shown as MSG-10302 on the page) was tagged safety_urgent and sits in the safety_urgent block with a same-day slot, which is Lauren's Tahoe message. It was classified as 'safety_urgent' as in her message the phrases 'faint grinding' and 'pedal goes further down'are mentioned. These two phrases are what triggered safety_urgent, even though Lauren's tone is calm and there's no alert code.
