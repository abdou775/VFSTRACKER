Hunter & Trigger 3.2.2 — ITA
Close V1 and disable its bridge in every Chrome profile. Keep the original Hunter / Trigger provider installed.
Windows: run START.bat using Python with PyQt5 (py -m pip install PyQt5 if needed).
Chrome > chrome://extensions > Developer mode > Load unpacked > extension. Reload the VFS Italy tab.
Use one VFS tab per profile. Test one profile first. Schedules are enabled at launch.
Times are minutes of each local hour. Apply schedules saves both rows. Pause both groups saves OFF.
SEARCH = blank urn_input. BOOKING = filled urn_input. Only the group label is cached per tab.
If the field has not appeared, no Trigger is selected. At Login without a known group only common Login minutes are used.
Complete any required CAPTCHA manually. The extension clicks an enabled Hunter button during the Login minute.
The next calendar option is selected in advance. The external Trigger controls actual execution.
Logs confirm clicks only. A missing option or unavailable button requires checking the external extension.
Pause before closing and verify the external trigger stopped. Closing the launcher can take time to be detected.
This independent scheduled edition replaces the old manual command panel. Do not run V1 concurrently.
Default Trigger minutes for both groups: 00,25,30,55. Use a fresh directory. Profiles has a Cards / Table switch. Use Find to search name, profile ID, visa, appointment or Killer text, the chips to filter (All, Online, Search, Booking, Issues, Offline) and Sort to order the list. Cards load in pages while scrolling; the counter shows matching and total profiles. Double-click Name or Visa in Table, or open Details from a card, to set local overrides. Clear an override to use detected values. Name and appointment use profile_label and appointment_label. Online means the extension contacted the launcher within 45 seconds. Saved labels and the last view/sort/filter are restored on the next launch; profiles without a live tab show as Offline.
Killer stage and log time describe the last timestamped entry. Last issue resets on Get available slots. No log means the panel is unavailable. The original error message or unrecognized last entry is sent locally. Local textarea fallback every 5 seconds.
Active Profile uses live values from profile_label and appointment_label. Separate open shadow roots and accessible frames are supported. The local 5-second sample is independent of Killer. Only changed data is forwarded.

V3.1 Payments
Disable all previous bridge versions. Keep this app running in a writable Windows folder.
Use one active applicant per Chrome profile. Check the name and profile ID before payment.
The extension reads visible error text on PayRequest only. No script runs on SATIM. It associates a payment with the most recent active profile in that Chrome session. If none is known it uses the extension client ID.
A new PayRequest or SATIM token saves the complete link in payments.sqlite with Windows DPAPI encryption. No automatic opening or payment. Profile ID and stage are visible locally. Copy link places sensitive data on your clipboard. Do not share links or the database.
First new SATIM link per owner (PayRequest saves silently): one beep, one spoken name (Windows voice), banner. Later links save silently, including after restart. Payments > Re-arm profile enables the next NEW token for that owner. An identical token never alerts again. The alert does not confirm successful payment.
If the launcher is unavailable, pending links wait in Chrome session memory until retry. Closing Chrome before retry can lose them. Moving to a fresh folder resets history unless you retain payments.sqlite on the same Windows account.

PayRequest retry is enabled on startup. Turn off Retry OOPS in the header to pause.
Only visible OOPS on the original PayRequest URL may reload after 15 seconds. Keep the launcher running. Chrome can delay background timers.
Requires a confirmed GET on that document (HTTP 200, 500, 502 or 504). POST, unknown method, rate limits, a different URL or a detected payment form are skipped.
SATIM stops retries in this Chrome profile. No automatic payment. A banner indicates SATIM was reached, not payment success.
Use Payments > Re-arm profile before another payment for that same person. Close the previous SATIM tab once finished.
When upgrading, close the prior launcher and retain payments.sqlite, schedules.json, profile_labels.json and ui_state.json in the program directory. Reload the updated extension before starting a new payment.
3.2.2: Go once is claimed per Chrome profile and scheduled minute before navigation, separately from Login. An open Login page is left untouched. Disable older copies of the bridge.

3.2.2: Schedules > Helper < 05:00 is enabled by default for each group. With Hunter enabled and the group identified, the actual #countdown_container MM:SS replaces fixed Go minutes. Exactly 05:00 waits. At 04:59 or below the extension navigates to Login once, even if already on Login. Missing or malformed values do not trigger a redirect. The latch requires a healthy reading (05:00 or higher) to reset and includes a 5-minute cooldown. Login clicks still follow Login / min. Disable Helper and Apply schedules to use fixed Go again.

3.2.2: Profiles shows original Killer errors as selectable plain text in Details (scroll for long messages). Cards show a one-line summary; use a card or double-click a Table row to open all fields, copy them, or edit local labels. Logs shows changes with the profile name. Last errors survive a temporarily unavailable panel. Get available slots clears the current error. Unknown last entries are displayed as Killer messages. Messages can contain personal information. Keep logs private.

3.2.2: Install the bridge from this extension folder, disable the previous bridge and reload the VFS dashboard. Logs displays the active reader version and detection method. If the profile shows Killer: Alt + click, hold Alt and left-click inside the read-only Killer log. A green outline confirms selection. Binding lasts until the page reloads or the box is replaced. Select only the Killer log, never an unrelated field. The launcher receives the original error block or the latest message, which may contain personal information.


