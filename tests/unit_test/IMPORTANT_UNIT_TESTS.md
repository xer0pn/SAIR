# Important Unit Tests

Below is a selection of 7 critical backend unit tests and 7 critical frontend unit tests from the SAIR system tests, formatted exactly as requested.

| no | test descrption | test cases | screenshots | passed? |
|---|---|---|---|---|
| UN01 | Verify accident detection when a vehicle remains stationary beyond the time threshold. | input: Vehicle stopped for 90 seconds<br>expected result: Accident detected | {image} | Passed |
| UN02 | Verify that congestion is not incorrectly flagged as an accident. | input: 3 stopped vehicles in the same lane<br>expected result: Traffic jam (congestion) is detected instead of an accident | {image} | Passed |
| UN03 | Verify that an accident event contains accurate location data. | input: Accident event generated<br>expected result: Event contains correct lane, bounding box, and centroid | {image} | Passed |
| UN04 | Verify that an alert is generated for an active accident. | input: Active accident detected by the core engine<br>expected result: Alert event is generated | {image} | Passed |
| UN05 | Verify that high severity incidents generate the appropriate notification. | input: 10-minute major incident detected<br>expected result: Notification generated with severity level "high" | {image} | Passed |
| UN06 | Verify that blocked lanes update automatically when an accident clears. | input: Accident clears and vehicle resumes motion<br>expected result: Blocked lanes data automatically updates to reflect clear lanes | {image} | Passed |
| UN07 | Verify system performance when checking multiple vehicles simultaneously. | input: 50 vehicles checked concurrently<br>expected result: Processing completes in less than 50 milliseconds | {image} | Passed |
| UN08 | Verify that the login form correctly calls the authentication service. | input: Valid email and password<br>expected result: Supabase signInWithPassword is called successfully | {image} | Passed |
| UN09 | Verify that adding a new camera calls the correct API endpoint. | input: Valid new camera details submitted<br>expected result: API create endpoint is called and camera is added | {image} | Passed |
| UN10 | Verify optimistic UI updates when an incident is resolved. | input: Admin clicks 'Resolve' on an incident<br>expected result: Incident status immediately updates to 'resolved' in the UI | {image} | Passed |
| UN11 | Verify batch override of traffic signals. | input: User sets all signals status via batch control<br>expected result: Batch API endpoint is called successfully | {image} | Passed |
| UN12 | Verify that the Add Camera modal prevents empty submissions. | input: User attempts to submit the Add Camera form with empty fields<br>expected result: Form submission is blocked and validation errors are shown | {image} | Passed |
| UN13 | Verify that clicking a camera marker on the map centers the view. | input: User clicks a camera pin on the interactive map<br>expected result: Map pans and zooms to the selected camera | {image} | Passed |
| UN14 | Verify that the dashboard accurately filters incidents by selected camera. | input: User clicks a camera filter in the dashboard<br>expected result: Only incidents matching that camera ID are displayed | {image} | Passed |
