# Knowledge Template API Analysis

**Specification:** [Current Knowledge API OpenAPI](api/knowledge_openapi.json)  
**Previous version:** [OpenAPI before template routes](api/knowledge_openapi_before_templates.json)  
**Analysis date:** 10 December 2026  
**Implementation status:** Documentation only; implementation folders remain empty.

## 1. Template concept

A Knowledge template is a reusable **configuration preset**. It captures
choices made during knowledge setup, so a later knowledge creation can start
from the same extraction, embedding, and chunking settings.

A template is not a knowledge record and does not contain the documents or
their page ranges. The current template request schemas contain no `file_id`,
`knowledge_name`, or page-range fields. When using a template, the user still
selects source files and names the new knowledge; the application combines
those request-specific inputs with the saved template configuration to build
the normal Knowledge create request.

## 2. Added API routes

All five operations use the OpenAPI `HTTPBearer` security scheme.

| Operation | Route | Purpose |
|---|---|---|
| `POST` | `/api/v1/knowledge/template` | Save a template configuration |
| `GET` | `/api/v1/knowledge/template` | List templates; optional exact `template_name` and `created_by` filters, `sort` (`Asc`/`Desc`, default `Desc`), `cursor`, and `limit` (default 20) |
| `GET` | `/api/v1/knowledge/template/{templateId}` | Retrieve one template for viewing/reuse |
| `PUT` | `/api/v1/knowledge/template/{templateId}` | Replace a template using the full configuration request body |
| `DELETE` | `/api/v1/knowledge/template/{templateId}` | Delete a template |

There is **no apply-template endpoint** in the spec. Applying a template is an
application workflow: retrieve the template, put its configuration into the
knowledge-creation form/request, collect files and `knowledge_name`, then call
the existing `POST /api/v1/knowledge/create` endpoint.

## 3. Saved configuration fields

`CreateKnowledgeTemplateRequest` and `UpdateKnowledgeTemplateRequest` contain:

- `template_name`: required string, 1–255 characters.
- `template_description`: optional nullable string, maximum 1000 characters.
- `operation`: optional nullable string, maximum 100 characters.
- `extract_headers`, `extract_footers`, `extract_hyperlinks`, `extract_tables`,
  `extract_images`: booleans defaulting to `false`.
- `is_embedding`: boolean defaulting to `false`.
- `embedding_model_id`: nullable string, maximum 100 characters; description
  says required when embeddings are enabled.
- `is_checker`: boolean defaulting to `false`.
- `strategy_id`: required string, 1–100 characters.
- `strategy_parameter`: arbitrary JSON object for strategy-specific settings.

### Schema gap: footnotes

The supplied OpenAPI snapshot omits `extract_footnotes` from both template
request schemas. User clarification (11 Dec 2026): this has since been solved
in the live template-based flow. Treat this as a stale-spec gap; refresh the
OpenAPI snapshot when the revised contract is available. The current snapshot
cannot be treated as the complete live template contract.

## 4. Suggested user and agent flow

### Save a template

1. The user configures extraction, embedding, and chunking in the UI.
2. The user explicitly chooses **Save as template** and supplies a name and
   optional description.
3. The backend builds the template payload from configuration fields only;
   it excludes file IDs, page ranges, and knowledge name.
4. The backend validates strategy parameters and embedding model against the
   current live catalogues, then calls `POST /api/v1/knowledge/template`.
5. The UI displays the saved template identifier and reloads the list.

Saving is a side effect. The Knowledge Processing Agent can prepare or validate
the payload, but should not save a template unless the user explicitly asks.

### Reuse a template

1. The UI/backend calls `GET /api/v1/knowledge/template` and lets the user
   choose a template; `GET /api/v1/knowledge/template/{templateId}` loads the
   complete configuration.
2. The application prefills the setup form and shows the template name and
   description.
3. The user reviews the loaded values, chooses documents/page ranges and
   enters a knowledge name.
4. The Knowledge Processing Agent treats the selected template as an explicit
   user constraint while planning. It must not silently replace those values.
5. The application revalidates the template against current strategy/model
   catalogues, then builds the normal create payload with current file IDs and
   knowledge name.

The agent may explain that a template is incompatible with a selected file or
current catalogue and recommend changes. Any changed configuration should be
shown for user review before creation.

## 5. Important API-spec gaps

1. Template create/list/get/update/delete success responses all have empty
   schemas. The UI needs examples that establish the template ID field, saved
   fields, timestamps, `created_by`, pagination envelope, and error responses.
2. The create schema description refers to `/api/v1/knowledge-template/`,
   while the actual path in `paths` is `/api/v1/knowledge/template`.
3. The update model describes a full replacement. The client should send the
   complete configuration on `PUT`; omitting a boolean may reset it to the
   default `false`.
4. The schema documents an embedding-model requirement in prose but does not
   encode a conditional validation rule. The backend must enforce
   `is_embedding=true` implies a valid `embedding_model_id`, and should define
   how to handle a model that is retired after saving.
5. `strategy_parameter` has no per-strategy schema here. Validate it using the
   live `/master/strategyParam` catalogue when saving and again when applying.
6. Name uniqueness, template ownership/visibility, tenant scoping, and whether
   `operation` should be fixed to `create` are unspecified.
7. The supplied spec omits `extract_footnotes`, but the user confirms the live template flow now supports it; refresh the spec snapshot.

## 6. Agent tool boundary

- **Knowledge Processing Agent:** can read/list and get templates to support
  user-directed reuse; can validate a selected template and create a knowledge
  request from it.
- **Orchestrator/Supervisor:** routes an explicit save/reuse intent and tracks
  the operation; it should not infer that a user wants to save a template.
- **Template writes:** `POST`, `PUT`, and `DELETE` should be separate,
  explicit, permission-checked tools with audit records. They are not
  model-autonomous planning actions.
- **Knowledge API:** remains the source of truth for template persistence and
  authorization. The agents receive only the data needed for the current task.

The new routes are a tool capability, not another agent. They extend the
Knowledge Processing workflow by allowing reusable configuration snapshots.
