import type { Trace } from "../types";

interface Props {
  trace?: Trace | null;
}

export default function About({ trace }: Props) {
  return (
    <details className="about">
      <summary>About THERMOPULSE</summary>

      <h4>What it does</h4>
      <p>
        THERMOPULSE learns how fast a room loses heat from that room's own temperature readings, combines
        it with tonight's outdoor forecast, and estimates how cold the room will get overnight. If a room
        where an elderly person or a baby sleeps is likely to fall below the caregiver's alert level, it
        emails the caregiver in the evening, with the cheapest change that would help.
      </p>

      <h4>Limits</h4>
      <ul>
        <li><strong>Cannot detect carbon monoxide.</strong> Use a certified CO alarm with any fuel-burning heater.</li>
        <li>It will not plan around charcoal or unvented fuel heaters indoors.</li>
        {(trace?.limitations ?? [])
          .filter((l) => !/carbon monoxide/i.test(l))
          .map((l, i) => <li key={i}>{l}</li>)}
        <li>Predictions are model estimates, not measurements. Fix effects marked "Team estimate" are assumed, not measured.</li>
      </ul>

      <h4>Data sources</h4>
      <ul>
        <li>Room readings: ESP32 + DHT22 sensor or a manual thermometer log.</li>
        <li>Outdoor temperature and forecast: Open-Meteo.</li>
        <li>Homes marked "Simulated data" use generated readings for testing.</li>
      </ul>

      <h4>Built on AWS</h4>
      <p>Lambda, API Gateway, DynamoDB, EventBridge Scheduler, SNS email and Amplify Hosting. Alert text is written from the engine's numbers by a fixed template; the Strands Agents / Amazon Bedrock version is built but not enabled on the deployed stack.</p>

      <h4>AI tools used to build it</h4>
      <p>Listed in the project write-up (docs/AI_USE.md).</p>
    </details>
  );
}
