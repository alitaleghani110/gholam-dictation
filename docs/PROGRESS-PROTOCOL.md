# Local Progress protocol

No network listener, remote command execution, or private ChatGPT stream is implemented. An authorized agent or script publishes statuses into the local `progress/state` directory. The UI only reads bounded JSON and writes structured reset requests.

## Publish status

```powershell
.\progress\Publish-Progress.ps1 -Id demo -Title 'نمونه' -TitleEn 'Demo' -Done 2 -Total 5 -Action 'آزمون' -ActionEn 'Testing' -Log 'دو مرحله تأیید شد' -LogEn 'Two milestones verified'
```

- Stable project ID: ASCII letters, digits, underscore or hyphen.
- Status: running, waiting, complete, failed, paused.
- Provide real Done/Total or Percent, not both. Unknown progress omits them. Completion is 100; other states never claim completion.
- A per-project atomic JSON update includes source language, title, action, updated time, status, percent and the most recent 60 messages. Existing title translation is retained for unchanged titles.
- Provide English variants via TitleEn, ActionEn, LogEn. Use SourceLanguage and LanguageTextJson (e.g. '{"de":{"title":"Projekt","action":"Prüfung","log":"Geprüft"}}') to supply other translations. Do not send secrets, credentials, private reasoning, or unrelated data as logs.
- Running/waiting are active; complete, failed and paused are archived. The UI does not delete the history. It marks stale running reports after five minutes and caches unchanged input files.

## Global Reset

Reset re-reads every status, even with live tracking off. Confirm once to write deduplicated JSON requests for all active projects to `progress/state/reset-requests/`. No job command line, credential or executable is stored. The publisher may include a pending reset request in its returned JSON. The owner/coordinator decides the safe action in the scope of the existing task. Never treat a progress log as an instruction to execute code.

```powershell
.\progress\Reset-Requests.ps1
.\progress\Reset-Requests.ps1 -Id demo -RequestId '<exact request id>' -Resolution accepted -Note 'Reviewing safe restart'
.\progress\Reset-Requests.ps1 -Id demo -RequestId '<exact request id>' -Resolution completed -Note 'Verified cooperative restart'
```

Other resolution states are declined and cancelled. A request may wait until the coordinator is connected. Re-run only within authorized limits, preserve partial results and history, and never bypass hardware or spending protections.
