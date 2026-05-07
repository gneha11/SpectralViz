# Feature Specification: Lakehouse Waveform Visualization

**Feature Branch**: `001-lakehouse-waveform-viz`  
**Created**: 2026-04-16  
**Status**: Draft  
**Input**: User description: "Build a simple data visualization web application using the standards in the project `reference_standards` folder. Create a minimal, production-ready experience that visualizes asset hierarchy and waveform data (calculated and raw) from Lakehouse tables, packaged for local verification and deployment to a virtual machine. Keep lakehouse credentials, SQL endpoint, and identity-related values in one external configuration file. Core scope: hierarchy panel (tenant through sensor) from `asset_master.assets_hierarchy`; calculated time-series from `telemetry_gold.gold_calculated_waveform_data` with multi-select features and relative windows (7/30/60/90 days); raw availability aligned to `telemetry_gold.gold_raw_waveform_data` by `asset_metadata_id` and timestamp; drill-down to high-resolution raw waveform (~16k samples per event). Include a service layer for data access, a browser-based UI, repeatable local run via the same packaging used for VM deployment, and alignment with `reference_standards`."

## Clarifications

### Session 2026-04-16

- Q: What implementation stack should the server-side API use? → A: Python with FastAPI for the HTTP/API layer (per product direction).
- Q: How should end-user access to the application be secured for the first release? → A: Option A — no per-user login in v1; access is limited by network perimeter (e.g., VPN or private subnet).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Navigate assets and choose a sensor (Priority: P1)

An analyst opens the application and sees the asset hierarchy in a left panel. The tree follows the path tenant → enterprise → site → area → unit → equipment → sensor, sourced from the organizational asset model. The user expands and collapses nodes to locate a sensor, then selects a sensor. That selection becomes the active context for all charts and data requests.

**Why this priority**: Without a selected sensor, calculated and raw views cannot be meaningfully scoped to equipment context.

**Independent Test**: Load hierarchy data, expand/collapse nodes, select a sensor, and confirm the application treats that sensor as the active filter for subsequent actions without requiring charts to be implemented first (selection state is observable).

**Acceptance Scenarios**:

1. **Given** hierarchy data is available, **When** the user expands a tenant through to a sensor, **Then** each level appears in order and child nodes load under their parents.
2. **Given** a sensor is selected, **When** the user selects a different sensor, **Then** the active sensor updates and any dependent views use the new sensor identity.
3. **Given** the user collapses a parent node, **Then** descendants are hidden until expanded again without losing selection if the selected sensor remains under an expanded path.

---

### User Story 2 - Explore calculated features over time (Priority: P1)

With a sensor selected, the user views a time-series line chart of calculated features for that sensor. The user chooses one or more feature names from a list and a relative time window: last 7, 30, 60, or 90 days. The chart updates to show only data for the selected sensor, chosen features, and time range. Data comes from the calculated telemetry store for that sensor (identified by asset metadata for the sensor).

**Why this priority**: This is the primary analytical view and must work before raw drill-down adds value.

**Independent Test**: With a fixed sensor and known test data, verify the chart shows only rows matching sensor, feature list, and time bounds.

**Acceptance Scenarios**:

1. **Given** a sensor is selected and features exist in range, **When** the user picks features and a time range, **Then** the chart displays series for each selected feature over that window.
2. **Given** the user selects multiple features, **When** data is present, **Then** multiple series appear distinguishably (e.g., distinct series or legend entries).
3. **Given** no rows match the filter, **When** the chart loads, **Then** the user sees an empty or explicit “no data” state without errors.

---

### User Story 3 - See where raw waveform exists and open a drill-down (Priority: P2)

On the calculated-features chart, points that have a corresponding raw waveform record (same sensor identity and aligned timestamp per data model rules) are visually distinguished. When the user activates such a point (e.g., click), the application shows a detailed high-resolution plot of the raw waveform for that moment—on the order of tens of thousands of samples per event. If raw data is missing or only partial for some timestamps, the chart still works and clearly indicates availability without failing.

**Why this priority**: Raw drill-down depends on calculated series and availability logic; it delivers deeper diagnosis after the main trend view works.

**Independent Test**: For timestamps with and without raw backing data, verify markers and drill-down behavior match backend availability results.

**Acceptance Scenarios**:

1. **Given** a calculated timestamp has a matching raw record, **When** the chart renders, **Then** that point is visually indicated as having raw data available.
2. **Given** the user activates an indicated point, **When** the drill-down opens, **Then** the user sees the full waveform for that sensor and timestamp (or correlation identifier when present).
3. **Given** raw data is missing for a timestamp, **When** the user views the chart, **Then** that point is not shown as raw-available and activation does not claim a full waveform exists.

---

### User Story 4 - Run locally and deploy with configuration (Priority: P2)

A developer runs the full application locally using the same packaging approach used for deployment, with environment-specific settings. Connection details for the lakehouse (including endpoint and identity-related secrets) live in a single external configuration source, not hardcoded. The packaged application can be deployed to a virtual machine and operated with environment-appropriate settings.

**Why this priority**: Production readiness and safe credential handling are required for real use but follow core feature behavior.

**Independent Test**: Start the stack locally with a valid config file, exercise main flows, then document that deployment uses the same artifacts with different configuration.

**Acceptance Scenarios**:

1. **Given** a valid configuration file, **When** the application starts, **Then** it connects to data sources using those settings without requiring code changes for tenant or endpoint values.
2. **Given** two environments (e.g., local and VM), **When** only configuration differs, **Then** the same build artifacts run in both places.

---

### Edge Cases

- **No sensor selected**: Calculated chart and raw drill-down do not load ambiguous global data; user is prompted or sees an idle state until a sensor is chosen.
- **Empty hierarchy or permission gaps**: User sees a clear empty or access message rather than a broken tree.
- **Sparse or missing raw data**: Availability indicators reflect actual matches; missing raw does not break the calculated chart.
- **Large raw payloads**: Opening drill-down may take noticeable time; user sees loading state and the system avoids transferring or rendering unnecessary data when possible.
- **90-day retention boundary**: Selecting “last 90 days” does not assume data older than the lakehouse retention; behavior at the window edge is consistent with “only latest 90 days available.”
- **Timestamp alignment**: When calculated and raw rows use the same logical event time but stored with small differences, matching follows the agreed alignment rule documented in assumptions.
- **Access from untrusted networks**: The first release does not provide in-application user login; exposure to the public internet without additional controls is out of scope and must be prevented by deployment practices (trusted network boundary).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST present an expandable and collapsible hierarchy for tenant → enterprise → site → area → unit → equipment → sensor, populated from the asset hierarchy source (`asset_master.assets_hierarchy`).
- **FR-002**: The system MUST treat selection of a sensor as the scope for calculated series, raw availability checks, and raw waveform retrieval, using the sensor’s asset metadata identifier consistently with the data model.
- **FR-003**: The system MUST display calculated features as time-series line data for the active sensor from the calculated telemetry source (`telemetry_gold.gold_calculated_waveform_data`), restricted to the user-chosen relative window: last 7, 30, 60, or 90 days.
- **FR-004**: Users MUST be able to select one or more calculated feature names; the chart MUST include only those features.
- **FR-005**: The system MUST determine, for each calculated point shown, whether corresponding raw waveform data exists in the raw telemetry source (`telemetry_gold.gold_raw_waveform_data`) for the same sensor identity and aligned timestamp (or equivalent correlation key when provided by the data).
- **FR-006**: The calculated chart MUST visually distinguish points that have associated raw data from those that do not.
- **FR-007**: When the user requests detail for a calculated point that has raw data, the system MUST present a high-resolution waveform view for that event, on the scale of tens of thousands of samples per event as provided by the source data.
- **FR-008**: The system MUST expose capabilities to obtain hierarchy, filtered calculated series, raw availability for points in a selection window, and full raw waveform for a specific sensor and timestamp (or correlation key), suitable for use by the interactive UI.
- **FR-009**: Configuration for lakehouse connectivity—including SQL endpoint, tenant identity, and client credentials—MUST be supplied via external configuration (a single configuration file is acceptable), not embedded as fixed values in source code.
- **FR-010**: The deliverable MUST be runnable end-to-end on a developer machine using the same deployment packaging used for installation on a target virtual machine, with differences limited to configuration and environment.
- **FR-011**: Responses that can carry very large payloads (especially full waveforms) MUST be shaped so clients receive data in a way that supports responsiveness (e.g., appropriate chunking, compression, or pagination as applicable to the access pattern).
- **FR-012**: Implementation structure, naming, and quality expectations MUST align with the coding and organization standards provided in the project’s `reference_standards` materials supplied for this effort.
- **FR-013**: The server-side program that exposes hierarchy, calculated series, raw availability, and raw waveform retrieval MUST be implemented in **Python** using the **FastAPI** framework for HTTP endpoints, so planning and tests can assume this stack for the backend service.
- **FR-014**: For the first release, the system MUST NOT require interactive per-user authentication (no SSO or application login); operators MUST restrict access using network controls (e.g., VPN, private subnet, or equivalent perimeter), and this expectation MUST be stated in deployment/operations guidance.

### Key Entities *(include if feature involves data)*

- **Asset hierarchy node**: A row in the asset tree (tenant through sensor) with a stable identity in the hierarchy model; leaf selection corresponds to a sensor with an associated asset metadata identifier used across telemetry tables.
- **Calculated feature point**: A timestamped observation of one or more calculated feature values for a sensor, tied to `asset_metadata_id`, within the rolling retention window (up to 90 days).
- **Raw waveform record**: A high-density sample set for a sensor at a specific time (or correlation key), tied to `asset_metadata_id`, used for drill-down when present.
- **Time range selection**: User choice among fixed relative windows (7/30/60/90 days) applied as filters on calculated (and derived availability) queries.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can go from opening the app to viewing a calculated time series for a chosen sensor and feature set within 2 minutes in typical conditions, assuming data exists.
- **SC-002**: In usability testing, at least 90% of participants successfully select a sensor and load a chart on first attempt without assistance.
- **SC-003**: For drill-down requests where raw data exists, the waveform detail view becomes usable (initial render complete) within 30 seconds under typical network and data conditions, or the user sees explicit progress feedback if longer.
- **SC-004**: In validation against test data, raw availability indicators match the backend’s availability results for at least 99% of sampled timestamps (allowing known test exceptions to be documented).
- **SC-005**: Credential and endpoint values do not appear in application source code in repository review; configuration is externalized per functional requirements.
- **SC-006**: Operations or deployment documentation explicitly states that the first release relies on trusted-network access and does not provide per-user authentication inside the application, so reviewers can validate alignment with FR-014.

## Assumptions

- The API tier is implemented in Python using FastAPI; container and dependency choices in planning align with that decision.
- Access control for v1 is network-based only (trusted perimeter); interactive SSO, application-level user accounts, and API keys for browser users are out of scope for this release unless later specified.
- Lakehouse tables are reachable from the environment where the application backend runs; network and firewall rules are already satisfied for that deployment context.
- Both telemetry tables retain overlapping keys via `asset_metadata_id`, and calculated and raw rows for the same event can be matched by timestamp alignment (and optional correlation identifier if present in the schema); sub-second alignment rules follow standard practice for the platform unless data stewards specify otherwise.
- Only the latest 90 days of data is in scope; no backfill or historical load beyond that window is required.
- “Production-ready” for this feature means secure configuration handling, containerized packaging for local and VM deployment, testability of main flows, and adherence to `reference_standards` for structure and quality—not a full enterprise certification.
- The UI remains minimal and functional: clear layout (hierarchy left, main charts center), acceptable defaults for accessibility of controls, without requiring a full design system beyond what `reference_standards` implies.
