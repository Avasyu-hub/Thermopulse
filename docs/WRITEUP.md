# THERMOPULSE — Writeup (draft, Sejal owns)

## Problem
Elderly people in poorly heated homes face dangerous indoor cold on winter nights, and the family members or volunteers who care for them cannot tell which night, which room, or which affordable fix matters. The WHO Housing and health guidelines recommend about 18 °C as a safe indoor temperature in cold seasons ([WHO 2018](https://www.ncbi.nlm.nih.gov/books/NBK535294/)). _(Add one cited Indian cold-wave figure.)_

## Who it's for
Caregivers: a son or daughter living away from an elderly parent, or a community/NGO volunteer during a cold wave.

## What we built
- One-night room learning from a cheap sensor (cooling-rate model fitted to real readings).
- Self-check on held-out readings (error in °C shown; no prediction if it fails).
- Nightly forecast-driven simulation: tonight's coldest hour per room.
- Fixes ranked by degrees per rupee (moving rooms uses measured data; physical fixes are labelled estimates).
- Safety rules in code: refuses to plan for indoor charcoal or unvented fuel heaters; never claims air is safe.
- Evening email alert with a plain-language explanation and a "Why?" decision trace.

## Where AWS fits
EventBridge Scheduler (nightly run) → Lambda (engine) → DynamoDB (readings, models, decisions) → Strands Agents on Bedrock (alert text) → SNS (email) → Amplify (dashboard). Infrastructure in AWS SAM.

## Data
Real overnight log from our own rooms (see `data/README.md`); outdoor temperature from Open-Meteo; test homes simulated and labelled.

## Limitations
One-zone model; range excludes forecast error; fix effects partly assumed; cannot detect carbon monoxide; demo Delhi home combines our real room model with Delhi's forecast (labelled).

## AI tools used
See `docs/AI_USE.md` (copy the table here before submitting).
