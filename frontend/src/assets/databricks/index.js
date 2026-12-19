import databricksUrl from "./databricks.svg";
import genieAgentUrl from "./genie-agent.svg";
import unityCatalogUrl from "./unity-catalog.svg";
import tableUrl from "./table.svg";
import aiSearchUrl from "./ai-search.svg";
import computeUrl from "./compute.svg";
import notebookUrl from "./notebook.svg";
import pipelinesUrl from "./pipelines.svg";
import jobsUrl from "./jobs.svg";
import dashboardUrl from "./dashboard.svg";

export const DATABRICKS_ICON_URLS = {
  databricks: databricksUrl,
  brand: databricksUrl,
  genie: genieAgentUrl,
  "genie-agent": genieAgentUrl,
  catalog: unityCatalogUrl,
  "unity-catalog": unityCatalogUrl,
  schemas: unityCatalogUrl,
  tables: tableUrl,
  table: tableUrl,
  functions: computeUrl,
  volumes: unityCatalogUrl,
  models: computeUrl,
  metric_views: dashboardUrl,
  "metric-views": dashboardUrl,
  ai_search: aiSearchUrl,
  "ai-search": aiSearchUrl,
  agents: computeUrl,
  compute: computeUrl,
  notebooks: notebookUrl,
  notebook: notebookUrl,
  workspace: notebookUrl,
  pipelines_jobs: pipelinesUrl,
  pipelines: pipelinesUrl,
  jobs: jobsUrl,
  dashboard: dashboardUrl,
  ai_stack: genieAgentUrl,
  workforce: jobsUrl,
};

export {
  databricksUrl,
  genieAgentUrl,
  unityCatalogUrl,
  tableUrl,
  aiSearchUrl,
  computeUrl,
  notebookUrl,
  pipelinesUrl,
  jobsUrl,
  dashboardUrl,
};
