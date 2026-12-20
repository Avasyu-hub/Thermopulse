import type { Trace } from "../types";

interface Props {
  trace?: Trace | null;
}

export default function About({ trace }: Props) {
  const extraLimits = (trace?.limitations ?? []).filter((l) => !/carbon monoxide/i.test(l));

  return (
    <section className="about-grid-card" aria-label="About THERMOPULSE">
      <div className="about-head">
        <h3>About THERMOPULSE</h3>
        <span className="about-sub">AWS Lambda · API Gateway · DynamoDB · EventBridge · SNS · Amplify</span>
      </div>
      <div className="about-cols">
        <div>
          <h4>What it does</h4>
          <p>
            Learns how fast each room loses heat from its own sensor log, combines that with tonight's
            outdoor forecast, and alerts the caregiver in the evening with the cheapest helpful change.
          </p>
        </div>
        <div>
          <h4>Honest limits</h4>
          <ul>
            <li><strong>Cannot detect carbon monoxide.</strong> Use a certified CO alarm with fuel heaters.</li>
            <li>Refuses to plan around indoor charcoal or unvented fuel heaters.</li>
            {extraLimits.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>Data &amp; AI disclosure</h4>
          <ul>
            <li>Room log: ESP32 + DHT22 sensor or CSV thermometer upload.</li>
            <li>Outdoor temperature &amp; forecast: Open-Meteo.</li>
            <li>Alert text uses a fixed template over engine numbers (Strands / Bedrock optional).</li>
          </ul>
        </div>
      </div>
    </section>
  );
}
