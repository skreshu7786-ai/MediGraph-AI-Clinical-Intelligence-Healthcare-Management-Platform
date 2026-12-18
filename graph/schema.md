# MediGraph AI – Clinical Knowledge Graph Schema (`graph/schema.md`)

## Overview
Curated ~200-node clinical knowledge graph stored in **Neo4j** supporting **1–3 hop Cypher discovery** (Module 02) and **evidence-linked reasoning** (Module 09).

> **Safety Note:** Graph edges represent published biomedical associations and guideline monitoring concepts — never automated diagnostic conclusions or prescriptive orders.

## Node Labels (200 Nodes Total)
| Label | Count | Key Properties |
|---|---|---|
| `Condition` | 35 | `id`, `name`, `category`, `icd10_group`, `description` |
| `Biomarker` | 40 | `id`, `name`, `feature_key`, `unit`, `normal_range`, `direction` |
| `RiskFactor` | 30 | `id`, `name`, `feature_key`, `modifiable`, `description` |
| `Symptom` | 25 | `id`, `name`, `feature_key`, `acuity`, `description` |
| `Pathway` | 25 | `id`, `name`, `system`, `description` |
| `Guideline` | 20 | `id`, `name`, `organization`, `year`, `url` |
| `MonitoringConcept` | 25 | `id`, `name`, `domain`, `cadence`, `description` |

## Relationship Types & Required Provenance Properties
Every relationship in the graph **must** store provenance metadata for Module 09:
- `source` (string): Primary society, trial, or textbook source (e.g., `"ACC/AHA 2019"`, `"ADA 2025"`, `"Framingham Heart Study"`).
- `citation` (string): Verifiable literature / guideline citation string.
- `evidence_level` (string): `"Class I / Level A"`, `"Class IIa / Level B"`, `"Observational Cohort"`, or `"Mechanistic"`.
- `confidence` (float in `[0.0, 1.0]`): Curated evidence confidence score.
- `mechanism` (string): Concise summary of the biological or clinical link.

Relationship types:
- `(:Biomarker)-[:INDICATES]->(:Condition)`
- `(:Biomarker)-[:ACTIVATES]->(:Pathway)`
- `(:RiskFactor)-[:ELEVATES_RISK_OF]->(:Condition)`
- `(:RiskFactor)-[:DRIVES]->(:Pathway)`
- `(:Pathway)-[:CONTRIBUTES_TO]->(:Condition)`
- `(:Condition)-[:MANIFESTS_AS]->(:Symptom)`
- `(:Condition)-[:COMPLICATES_TO]->(:Condition)`
- `(:Condition)-[:SUPPORTED_BY]->(:Guideline)`
- `(:Condition)-[:MONITORED_BY]->(:MonitoringConcept)`
- `(:Biomarker)-[:MONITORED_BY]->(:MonitoringConcept)`

## Indexes & Constraints
- Unique constraints on `(n:<Label> {id})` for all 7 node labels.
- Index on `Biomarker(feature_key)` and `RiskFactor(feature_key)` so model SHAP drivers and abnormal patient measurements map directly to graph entry nodes for 1–3 hop Cypher traversals.
