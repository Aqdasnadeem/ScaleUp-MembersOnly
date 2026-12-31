import { parseProductRanking, type ProductRankingResponse } from "./product-ranking";
import { parseAnomalies, parseDetectionResult, type AnomaliesResponse, type DetectionResult } from "./anomalies";
import { parseAgentHistory, parseAgentSession, type AgentSession } from "./agent";
import {
  parseExpenseCategories,
  parseExpenseEntries,
  type ExpenseCategoriesResponse,
  type ExpenseEntriesResponse,
} from "./expenses";
import {
  parseInventoryAlerts,
  parseInventoryHistory,
  parseInventoryProduct,
  parseInventoryProducts,
  type InventoryAlertsResponse,
  type InventoryHistoryResponse,
  type InventoryProduct,
} from "./inventory";
import {
  parseFeedbackSummary,
  parseFeedbackTopicItems,
  type FeedbackSummary,
  type FeedbackTopicItems,
} from "./feedback";

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const TOKEN_KEY = "scaleup_token";
const ROLE_KEY = "scaleup_role";

export type AccountRole = "business_user" | "super_admin";

export interface AdminBusiness {
  business_id: string;
  business_name: string;
  status: "active" | "suspended";
  plan: "free" | "pro";
  stored_plan: "free" | "pro";
  plan_expires_at: string | null;
  created_at: string;
}

export interface AdminUser {
  user_id: string;
  business_id: string | null;
  email: string;
  role: AccountRole;
  is_active: boolean;
  created_at: string;
}

export interface AdminJob {
  job_id: string;
  business_id: string;
  upload_type: UploadType;
  status: JobStatus;
  error_message: string | null;
  total_rows: number | null;
  loaded_rows: number | null;
  rejected_rows: number | null;
  skipped_rows: number | null;
  created_at: string;
}

export interface AdminOverview {
  businesses_by_status: Record<string, number>;
  businesses_by_plan: Record<string, number>;
  users_count: number;
  jobs_last_7_days: Record<string, number>;
  failed_jobs: number;
  rows_loaded_per_business: Record<string, number>;
}

interface AdminPage<T> {
  total: number;
  limit: number;
  offset: number;
  items: T[];
}

export type UploadType = "sales" | "inventory" | "expenses" | "feedback";
export type JobStatus =
  | "pending"
  | "processing"
  | "completed"
  | "completed_with_warnings"
  | "failed"
  | "replaced";

export interface AuthResponse {
  access_token: string;
  token_type: string;
  business_id: string | number | null;
  business_name: string | null;
  role: AccountRole;
}

export interface MeResponse {
  business_id: string | number;
  business_name: string;
  currency: string;
  date_format: string;
}

export interface PreviewResponse {
  columns: string[];
  suggested_mapping: Record<string, string | null> | null;
  saved_mapping: Record<string, string | null> | null;
  fields: unknown;
  required: unknown;
  needs_snapshot_date: boolean;
}

export interface UploadJob {
  job_id: string | number;
  upload_type: UploadType;
  file_name: string;
  status: JobStatus;
  total_rows: number | null;
  loaded_rows: number | null;
  skipped_rows: number | null;
  rejected_rows: number | null;
  returned_rows: number | null;
  message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface UploadErrorRow {
  row: number;
  column: string | null;
  reason: string;
}

export interface UploadJobDetail extends UploadJob {
  error_report: UploadErrorRow[];
}

export type SalesTrendInterval = "daily" | "monthly";

export interface SalesAnalyticsResponse {
  start_date: string;
  end_date: string;
  interval: SalesTrendInterval;
  metrics: {
    gross_revenue: number;
    orders: number;
    average_order_value: number;
  };
  trend: Array<{
    period: string;
    gross_revenue: number;
    orders: number;
  }>;
}

export type CreateUploadResult =
  | { kind: "queued"; job_id: string | number; status: "pending" }
  | { kind: "skipped"; existing_job_id: string | number }
  | { kind: "duplicate"; existing_job_id: string | number };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
  } catch {
    throw new ApiError("Unable to save your session in this browser.", 0);
  }
}

export function getRole(): AccountRole | null {
  if (typeof window === "undefined") return null;
  try {
    const role = window.localStorage.getItem(ROLE_KEY);
    return role === "super_admin" || role === "business_user" ? role : null;
  } catch {
    return null;
  }
}

export function setRole(role: AccountRole): void {
  try {
    window.localStorage.setItem(ROLE_KEY, role);
  } catch {
    throw new ApiError("Unable to save your account role in this browser.", 0);
  }
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(ROLE_KEY);
  } catch (reason) {
    console.error("Unable to clear the saved session.", reason);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isJobId(value: unknown): value is string | number {
  return typeof value === "string" || typeof value === "number";
}

function detailMessage(body: unknown): string | null {
  if (!isRecord(body)) return null;
  const detail = body.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (typeof item === "string") return item;
      if (isRecord(item) && typeof item.msg === "string") {
        return item.msg.replace(/^Value error, /, "");
      }
      return "";
    }).filter(Boolean);
    if (messages.length) return messages.join(" ");
  }
  return null;
}

function redirectToLogin(): void {
  if (typeof window === "undefined") return;
  clearToken();
  window.location.replace("/login");
}

async function request(
  path: string,
  init: RequestInit = {},
  authenticated = true,
  acceptedStatuses: number[] = [],
): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = authenticated ? getToken() : null;
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API}${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Cannot reach the FastAPI server. Check your connection and try again.", 0);
  }

  if (response.status === 401 && authenticated) redirectToLogin();
  if (!response.ok && !acceptedStatuses.includes(response.status)) {
    let body: unknown = null;
    try {
      body = await response.clone().json();
    } catch {
      body = null;
    }
    throw new ApiError(
      detailMessage(body) ?? `Request failed with status ${response.status}.`,
      response.status,
    );
  }
  return response;
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const response = await request(path, init, authenticated);
  return response.json() as Promise<T>;
}

export interface BillingMe {
  plan: "free" | "pro";
  plan_expires_at: string | null;
  limits: {
    uploads_per_month: number;
    max_rows_per_file: number;
    questions_per_day: number;
  };
  usage: { uploads_this_month: number };
}

export function getBillingMe(): Promise<BillingMe> {
  return requestJson("/billing/me");
}

export function checkout(): Promise<{ payment_id: number | string; plan: "free" | "pro"; plan_expires_at: string }> {
  return requestJson("/billing/checkout", { method: "POST" });
}

export function adminOverview(): Promise<AdminOverview> {
  return requestJson("/admin/overview");
}

export function adminListBusinesses(options: { q?: string; limit?: number; offset?: number } = {}): Promise<AdminPage<AdminBusiness>> {
  const query = new URLSearchParams({ q: options.q ?? "", limit: String(options.limit ?? 20), offset: String(options.offset ?? 0) });
  return requestJson(`/admin/businesses?${query.toString()}`);
}

export function adminGetBusiness(id: string): Promise<AdminBusiness> {
  return requestJson(`/admin/businesses/${encodeURIComponent(id)}`);
}

export function adminCreateBusiness(name: string): Promise<AdminBusiness> {
  return requestJson("/admin/businesses", { method: "POST", body: JSON.stringify({ business_name: name }) });
}

export function adminUpdateBusiness(id: string, patch: { business_name?: string; status?: "active" | "suspended" }): Promise<AdminBusiness> {
  return requestJson(`/admin/businesses/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(patch) });
}

export function adminDeleteBusiness(id: string): Promise<AdminBusiness> {
  return requestJson(`/admin/businesses/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function adminUpdatePlan(id: string, plan: "free" | "pro"): Promise<AdminBusiness> {
  return requestJson(`/admin/businesses/${encodeURIComponent(id)}/plan`, { method: "PATCH", body: JSON.stringify({ plan }) });
}

export function adminListUsers(options: { businessId?: string; limit?: number; offset?: number } = {}): Promise<AdminPage<AdminUser>> {
  const query = new URLSearchParams({ limit: String(options.limit ?? 20), offset: String(options.offset ?? 0) });
  if (options.businessId) query.set("business_id", options.businessId);
  return requestJson(`/admin/users?${query.toString()}`);
}

export function adminCreateUser(body: { business_id: string; email: string; password: string }): Promise<AdminUser> {
  return requestJson("/admin/users", { method: "POST", body: JSON.stringify(body) });
}

export function adminUpdateUser(id: string, patch: { email?: string; is_active?: boolean; password?: string }): Promise<AdminUser> {
  return requestJson(`/admin/users/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(patch) });
}

export function adminDeleteUser(id: string): Promise<AdminUser> {
  return requestJson(`/admin/users/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function adminListJobs(limit = 50): Promise<{ items: AdminJob[] }> {
  return requestJson(`/admin/jobs?limit=${encodeURIComponent(String(limit))}`);
}

export async function askAgent(question: string): Promise<AgentSession> {
  const response = await request("/agent/questions", {
    method: "POST",
    body: JSON.stringify({ question }),
    signal: AbortSignal.timeout(300000),
  });
  return parseAgentSession(await response.json());
}

export async function getAgentHistory(): Promise<AgentSession[]> {
  const response = await request("/agent/history", { cache: "no-store", signal: AbortSignal.timeout(30000) });
  return parseAgentHistory(await response.json());
}

export function signup(
  business_name: string,
  email: string,
  password: string,
): Promise<AuthResponse> {
  return requestJson<AuthResponse>(
    "/auth/signup",
    { method: "POST", body: JSON.stringify({ business_name, email, password }) },
    false,
  );
}

export function login(email: string, password: string): Promise<AuthResponse> {
  return requestJson<AuthResponse>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ email, password }) },
    false,
  );
}

export function me(): Promise<MeResponse> {
  return requestJson<MeResponse>("/auth/me");
}

export function previewUpload(file: File, uploadType: UploadType): Promise<PreviewResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("upload_type", uploadType);
  return requestJson<PreviewResponse>("/uploads/preview", { method: "POST", body: form });
}

export async function createUpload(options: {
  file: File;
  uploadType: UploadType;
  mapping?: Record<string, string>;
  snapshotDate?: string;
  onDuplicate?: "skip";
}): Promise<CreateUploadResult> {
  const form = new FormData();
  form.append("file", options.file);
  form.append("upload_type", options.uploadType);
  if (options.mapping) form.append("mapping", JSON.stringify(options.mapping));
  if (options.snapshotDate) form.append("snapshot_date", options.snapshotDate);
  if (options.onDuplicate) form.append("on_duplicate", options.onDuplicate);

  const response = await request("/uploads", { method: "POST", body: form }, true, [409]);
  const body: unknown = await response.json();
  const result = isRecord(body) ? body : {};

  if (response.status === 200 && result.status === "skipped" && isJobId(result.existing_job_id)) {
    return { kind: "skipped", existing_job_id: result.existing_job_id };
  }
  if (
    response.status === 409
    && result.warning === "same_file_already_loaded"
    && isJobId(result.existing_job_id)
  ) {
    return { kind: "duplicate", existing_job_id: result.existing_job_id };
  }
  if (response.status === 202 && isJobId(result.job_id)) {
    return {
      kind: "queued",
      job_id: result.job_id,
      status: "pending",
    };
  }
  throw new ApiError("The server returned an unexpected upload response.", response.status);
}

export function listUploads(limit?: number): Promise<{ items: UploadJob[] }> {
  const query = limit === undefined ? "" : `?limit=${encodeURIComponent(String(limit))}`;
  return requestJson<{ items: UploadJob[] }>(`/uploads${query}`);
}

export function getSalesAnalytics(options: {
  startDate: string;
  endDate: string;
  interval: SalesTrendInterval;
}): Promise<SalesAnalyticsResponse> {
  const query = new URLSearchParams({
    start_date: options.startDate,
    end_date: options.endDate,
    interval: options.interval,
  });
  return requestJson<SalesAnalyticsResponse>(`/analytics/sales?${query.toString()}`);
}

export async function getFeedbackSummary(): Promise<FeedbackSummary> {
  const response = await request("/analytics/feedback/summary");
  return parseFeedbackSummary(await response.json());
}

export async function getFeedbackByTopic(
  topic: string,
  options: { limit?: number; offset?: number } = {},
): Promise<FeedbackTopicItems> {
  const query = new URLSearchParams({
    limit: String(options.limit ?? 100),
    offset: String(options.offset ?? 0),
  });
  const response = await request(
    `/analytics/feedback/topics/${encodeURIComponent(topic)}?${query.toString()}`,
  );
  const result = parseFeedbackTopicItems(await response.json());
  if (result.topic !== topic) {
    throw new Error("The server returned feedback for a different topic.");
  }
  return result;
}

export async function getProductRanking(options: {
  startDate: string;
  endDate: string;
}): Promise<ProductRankingResponse> {
  const query = new URLSearchParams({ start_date: options.startDate, end_date: options.endDate });
  const response = await request(`/analytics/products?${query.toString()}`);
  const payload: unknown = await response.json();
  return parseProductRanking(payload);
}

export async function getExpenseCategories(month: string): Promise<ExpenseCategoriesResponse> {
  const query = new URLSearchParams({ month });
  const response = await request(`/analytics/expenses?${query.toString()}`);
  const result = parseExpenseCategories(await response.json());
  if (result.month !== month) throw new Error("The server returned expenses for a different month.");
  return result;
}

export async function getAnomalies(startDate: string, endDate: string): Promise<AnomaliesResponse> {
  const body = await (await request("/anomalies")).json();
  let anomalies = parseAnomalies(body);
  if (anomalies.some((item) => item.type === "inventory")) {
    // Names are optional; the results still display without them.
    const products = await getInventoryProducts().catch(() => null);
    if (products) {
      anomalies = parseAnomalies(body, new Map(products.map((item) => [String(item.product_id), item.product_name])));
    }
  }
  return {
    start_date: startDate,
    end_date: endDate,
    anomalies: anomalies.filter((item) => item.date >= startDate && item.date <= endDate),
  };
}

export async function runAnomalyDetection(): Promise<DetectionResult> {
  const response = await request("/anomalies/run", { method: "POST" });
  return parseDetectionResult(await response.json());
}

export async function getExpenseEntries(month: string, category: string): Promise<ExpenseEntriesResponse> {
  const query = new URLSearchParams({ month, category });
  const response = await request(`/analytics/expenses/entries?${query.toString()}`);
  const result = parseExpenseEntries(await response.json());
  if (result.month !== month || result.category !== category) {
    throw new Error("The server returned entries for a different month or category.");
  }
  return result;
}

export async function getInventoryAlerts(): Promise<InventoryAlertsResponse> {
  const response = await request("/analytics/inventory/alerts");
  const payload: unknown = await response.json();
  return parseInventoryAlerts(payload);
}

export async function getInventoryProduct(productId: string): Promise<InventoryProduct> {
  const response = await request(`/analytics/inventory/products/${encodeURIComponent(productId)}`);
  const payload: unknown = await response.json();
  return parseInventoryProduct(payload);
}

export async function getInventoryProducts(): Promise<InventoryProduct[]> {
  const response = await request("/analytics/inventory/products");
  const payload: unknown = await response.json();
  return parseInventoryProducts(payload);
}

export async function getInventoryHistory(productId: string): Promise<InventoryHistoryResponse> {
  const response = await request(`/analytics/inventory/products/${encodeURIComponent(productId)}/history`);
  const payload: unknown = await response.json();
  const history = parseInventoryHistory(payload);
  if (String(history.product_id) !== productId) {
    throw new Error("The server returned inventory history for a different product.");
  }
  return history;
}

export function getUpload(jobId: string | number): Promise<UploadJobDetail> {
  return requestJson<UploadJobDetail>(`/uploads/${encodeURIComponent(String(jobId))}`);
}

export async function downloadTemplate(type: UploadType): Promise<void> {
  const response = await request(`/uploads/template/${encodeURIComponent(type)}`);
  const objectUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = `scaleup_${type}_template.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
