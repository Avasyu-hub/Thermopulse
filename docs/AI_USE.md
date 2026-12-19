# AI tools used (required in the writeup)

Each member adds one line per tool. Be specific about what it was used for.

| Member | Tool | Used for |
|---|---|---|
| Avasyu (team lead) | Claude | Idea refinement, architecture, work plan, contract, engine specification and mock data generator. |
| Avasyu (M1, engine) | Claude Code and Gemini | Engine modules and automated tests developed from ENGINE_SPEC. Avasyu checked results against the specification and mock data. |
| Dhruba (M2, cloud) | Claude & Gemini | AWS SAM template (`infra/template.yaml`), Lambda handlers (`api`, `nightly`), DynamoDB/Open-Meteo/request-builder/fixture pipeline, and demo seed script; reviewed, deployed to `ap-south-1`, and verified end-to-end against `EXPECTED.md`. |
| Avasyu (M3, front end) | Claude | React dashboard components generated from the project contract and mock data, reviewed and tested by Avasyu. |
| Sejal (M4, data/sensor/AI text) | Claude | Explainer implementation, fixed-template alert generation, number-checking logic, test development and debugging. |

## In-product AI status

The current deployed explainer uses validated, fixed-template messages based on the engine's output. Strands Agents and Amazon Bedrock integration are not enabled on the deployed stack. Alert messages are therefore currently template-generated, not Bedrock-generated.
