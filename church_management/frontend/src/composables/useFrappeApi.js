/**
 * Composable for making Frappe API calls.
 * Wraps fetch with CSRF token handling and JSON parsing.
 */

function getCsrfToken() {
  // Injected by church_management.html template
  if (window.csrfToken) return window.csrfToken;
  // Fallback: Frappe desk pages
  if (window.frappe?.csrf_token) return window.frappe.csrf_token;
  return "";
}

/** Text of an HTML message; for <details><summary>…</summary>…</details> only the summary. */
function plainText(html) {
  if (!html) return "";
  const div = document.createElement("div");
  div.innerHTML = html;
  const summary = div.querySelector("summary");
  return (summary || div).textContent.trim();
}

/**
 * The messages Frappe sends with an error (frappe.throw / msgprint): a JSON
 * list of JSON-encoded {message, title, ...} objects in `_server_messages`.
 * Tracebacks are switched off on the server, so these are what users see.
 */
function serverMessages(error) {
  try {
    return JSON.parse(error._server_messages || "[]")
      .map((m) => {
        try {
          const o = JSON.parse(m);
          return plainText(typeof o === "string" ? o : o.message);
        } catch {
          return plainText(m);
        }
      })
      .filter(Boolean);
  } catch {
    return [];
  }
}

/*
 * A page keeps the CSRF token it was rendered with. After a login in another
 * tab, a session expiry or a server restart that token is stale and every POST
 * fails with CSRFTokenError (HTTP 400). Fetch the live token once (shared by
 * all requests failing at the same moment) and retry each request one time.
 */
let tokenRefresh = null;

function refreshCsrfToken() {
  if (!tokenRefresh) {
    tokenRefresh = fetch("/api/method/church_management.api.session.csrf_token", {
      headers: { Accept: "application/json" },
      cache: "no-store",
    })
      .then((res) => (res.ok ? res.json() : {}))
      .then((data) => {
        const token = data.message || "";
        window.csrfToken = token;
        if (window.frappe) window.frappe.csrf_token = token;
        return token;
      })
      .catch(() => "")
      .finally(() => {
        tokenRefresh = null;
      });
  }
  return tokenRefresh;
}

async function request(url, options = {}, retried = false) {
  const isForm = options.body instanceof FormData;
  const headers = {
    Accept: "application/json",
    ...(isForm ? {} : { "Content-Type": "application/json" }),
    "X-Frappe-CSRF-Token": getCsrfToken(),
    ...options.headers,
  };

  const res = await fetch(url, { ...options, headers });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ message: res.statusText }));
    if (res.status === 400 && error.exc_type === "CSRFTokenError" && !retried) {
      await refreshCsrfToken();
      return request(url, options, true);
    }
    const messages = serverMessages(error);
    const exception = (error.exception || "").replace(/^[\w.]+:\s*/, "");
    const err = new Error(messages[0] || error.message || plainText(exception) || `HTTP ${res.status}`);
    err.status = res.status;
    err.messages = messages;
    err.excType = error.exc_type;
    throw err;
  }

  const data = await res.json();
  return data.message !== undefined ? data.message : data;
}

/**
 * Call a whitelisted Frappe method.
 * @param {string} method - Dotted method path (e.g. "church_management.api.disbursement.get_list")
 * @param {object} params - Method arguments
 */
export function call(method, params = {}) {
  return request("/api/method/" + method, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

/**
 * Get a list of documents.
 */
export function getList(doctype, { fields, filters, orderBy, limit, start } = {}) {
  const params = new URLSearchParams();
  params.set("doctype", doctype);
  if (fields) params.set("fields", JSON.stringify(fields));
  if (filters) params.set("filters", JSON.stringify(filters));
  if (orderBy) params.set("order_by", orderBy);
  if (limit) params.set("limit_page_length", limit);
  if (start) params.set("limit_start", start);

  return request("/api/resource/" + doctype + "?" + params.toString());
}

/**
 * Get a single document.
 */
export function getDoc(doctype, name) {
  return request(`/api/resource/${doctype}/${encodeURIComponent(name)}`);
}

/**
 * Save (create or update) a document.
 */
export function saveDoc(doc) {
  if (doc.name && !doc.__islocal) {
    return request(`/api/resource/${doc.doctype}/${encodeURIComponent(doc.name)}`, {
      method: "PUT",
      body: JSON.stringify(doc),
    });
  }
  return request(`/api/resource/${doc.doctype}`, {
    method: "POST",
    body: JSON.stringify(doc),
  });
}

/**
 * Delete a document.
 */
export function deleteDoc(doctype, name) {
  return request(`/api/resource/${doctype}/${encodeURIComponent(name)}`, {
    method: "DELETE",
  });
}

/**
 * Upload a file through Frappe's upload_file; returns the response message
 * (the File doc, with file_url).
 * @param {File} file
 * @param {object} fields - Extra form fields (is_private, folder, ...)
 */
export function upload(file, fields = {}) {
  const fd = new FormData();
  fd.append("file", file, file.name);
  for (const [k, v] of Object.entries(fields)) fd.append(k, v);
  return request("/api/method/upload_file", { method: "POST", body: fd });
}

export function useFrappeApi() {
  return { call, getList, getDoc, saveDoc, deleteDoc, upload };
}
