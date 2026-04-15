# What `filter in ("R&R_Components")` means in Jira JQL

## Short answer

`R&R_Components` is the **name of a saved filter** in your Jira project (like a saved search). It is **not** a special Jira keyword.

When you write:

```text
filter in ("R&R_Components")
```

Jira **does not** embed the text `R&R_Components` into the query. It **resolves** that clause to whatever **JQL string** was stored when someone created/updated the filter named `R&R_Components`.

So the real question — *what criteria define R&R components?* — is answered only by **that stored JQL** (or by opening the filter in the UI).

## Your combined query

```text
filter in ("R&R_Components")
AND filter in ("IMS_26.7")
AND status not in ("Ready for verification", "Closed", "Waiting For Build")
```

- **`R&R_Components`** → first saved filter (expanded to its full JQL).
- **`IMS_26.7`** → second saved filter (expanded to its full JQL).
- **`AND`** → intersection: issues must match **both** expanded filters **and** the status line.

So `IMS_26.7` is **another** named filter (often a release / version / board scope), not a component name.

**Case:** Jira usually accepts `filter in` (lowercase). Use the same spelling as the saved filter name.

## How to see the actual JQL in Jira (UI)

1. **Issues → Search for issues**.
2. Open **Advanced** search.
3. Load or search for the saved filter **R&R_Components** (or pick it from **Filters** / favourites).
4. The editor shows the **resolved** JQL (what `filter in ("R&R_Components")` expands to).

Repeat for **IMS_26.7**.

## How to print JQL from the API (this repo)

From repo root (needs `JiraAccess.txt` or `JIRA_USER` / `JIRA_TOKEN`):

```text
python .cursor/scripts/fetch_jira_saved_filter_jql.py "R&R_Components" "IMS_26.7"
```

## Relation to `rr_components.py` in this repo

The script `refresh_rr_components_cache.py` loads issues with **only**:

```text
filter in ("R&R_Components")
```

It does **not** apply `IMS_26.7` or your status exclusion. So the **component union** in `rr_components.py` can differ from components on issues matching your **full** three-part query. For a tighter list, refresh the cache using JQL that matches your workflow (or a dedicated filter that mirrors it).
