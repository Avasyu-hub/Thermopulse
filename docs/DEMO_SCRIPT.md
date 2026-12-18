# Demo video script (Sejal owns; Avasyu reviews) — under 3:00

Every number on screen comes from the app. Predicted values are labelled "model estimate". Simulated homes are labelled "simulated".

| Time | Shot | Voice-over (draft) | Who prepares |
|---|---|---|---|
| 0:00–0:15 | Phone buzzes: SNS email from THERMOPULSE (Delhi home) | "At 3 AM tonight, Dadi's bedroom will fall to about [min_c] °C. Her son is 1,500 km away." | Dhruba (scheduled run), Sejal |
| 0:15–0:45 | Sensor on the wall; cooling curve from our real overnight log | "One cheap sensor, one night of readings. THERMOPULSE learns how fast each room loses heat." | Sejal |
| 0:45–1:15 | Validation chart (measured vs predicted, RMSE) | "Before it says anything, it checks itself on readings it never saw. Error: [rmse] °C." | Aheli, Avasyu |
| 1:15–1:45 | Delhi home: tonight chart, coldest hour, fixes in rupees. Label: "room model from our real room, Delhi forecast" | "Every evening it pulls tonight's forecast and simulates the night, room by room." | Aheli |
| 1:45–2:05 | Pick "Sleep in the Inner room"; open "Why?" | "The cheapest fix is free. And every decision shows its evidence." | Aheli |
| 2:05–2:20 | Sensor-next-to-heater home → "Check the sensor" | "When the data is wrong, it says so instead of guessing." | Aheli |
| 2:20–2:35 | Angithi home → refusal + warning | "And when the setup is dangerous, it refuses to plan." | Aheli |
| 2:35–3:00 | Architecture diagram; EventBridge schedule; CloudWatch log line; DynamoDB item; SNS; Amplify URL | "Built on AWS: EventBridge, Lambda, DynamoDB, SNS, Strands Agents on Bedrock, and Amplify." | Dhruba |

Checklist before recording: real numbers filled from the app (no typed numbers), screen at 1080p, captions on, total < 3:00.
