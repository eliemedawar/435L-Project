// Run one folder of a Postman collection with Newman and save redacted request/response records.
// Developed by: Zoulfikar Shokor (Elie Medawar's run_newman_folder.cjs, with a portable newman lookup).
//   node postman/run_newman_zoulfikar.cjs <collection.json> <private-env.json> <folder name or "-"> <output.json>
// Folder B reuses the tokens saved by folder A through a state file next to the output (never committed).
const fs = require('fs');
const path = require('path');
// newman from the project's local tooling folder, or from NODE_PATH (e.g. inside the postman/newman image).
let newman;
try { newman = require('../.local/tooling/node_modules/newman'); } catch { newman = require('newman'); }

const [collectionFile, envFile, folder, outputFile] = process.argv.slice(2);
const privateValues = JSON.parse(fs.readFileSync(envFile, 'utf8'));
const stateFile = path.join(path.dirname(envFile), 'newman_state.json');
const state = fs.existsSync(stateFile) ? JSON.parse(fs.readFileSync(stateFile, 'utf8')) : {};
const secrets = Object.entries({...privateValues, ...state}).filter(([k]) => /password|token|key/i.test(k)).map(([, v]) => v).filter(Boolean);

function redact(value, key = '') {
  if (/password|token|authorization|service.?key|secret/i.test(key)) return '[REDACTED]';
  if (Array.isArray(value)) return value.map(v => redact(v));
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, redact(v, k)]));
  if (typeof value === 'string') {
    for (const s of secrets) value = value.split(s).join('[REDACTED]');
    return value.replace(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g, '[REDACTED JWT]');
  }
  return value;
}

const collection = JSON.parse(fs.readFileSync(collectionFile, 'utf8'));
for (const [key, value] of Object.entries(state)) {
  const variable = collection.variable.find(v => v.key === key);
  if (variable) variable.value = value;
}
const records = [];
const run = newman.run({
  collection, folder: folder === '-' ? undefined : folder,
  // Base URLs may be overridden in the private environment (e.g. host.docker.internal when Newman runs in Docker).
  environment: {name: 'private', values: Object.entries(privateValues).map(([key, value]) => ({key, value, enabled: true}))},
  reporters: [], timeoutRequest: 20000,
}, (error, summary) => {
  if (error) throw error;
  const saved = {};
  const keep = /^(token_|playbook_id$|critical_notification_id$)/;
  for (const scope of [summary.collection.variables, summary.environment && summary.environment.values])
    if (scope) for (const v of scope.members) if (keep.test(v.key) && v.value) saved[v.key] = v.value;
  fs.writeFileSync(stateFile, JSON.stringify({...state, ...saved}));
  const result = {source: 'Actual Newman (Postman runtime) execution; secrets redacted', collection: path.basename(collectionFile),
    folder, executed_at: new Date().toISOString(), requests: summary.run.stats.requests, assertions: summary.run.stats.assertions,
    failures: summary.run.failures.map(f => ({name: f.error.name, message: redact(f.error.message), request: f.source && f.source.name})),
    records};
  fs.writeFileSync(outputFile, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify({folder, requests: result.requests.total, assertions: result.assertions.total,
    failed: result.assertions.failed, failures: result.failures}, null, 1));
  process.exitCode = result.failures.length ? 1 : 0;
});
run.on('request', (err, args) => {
  let response = null, body = null;
  try { response = JSON.parse(args.response.stream.toString()); } catch { response = args.response && args.response.stream && args.response.stream.toString(); }
  try { body = JSON.parse(args.request.body && args.request.body.raw || 'null'); } catch { body = args.request.body && args.request.body.raw; }
  const headers = {};
  for (const h of args.request.headers.members) headers[h.key] = h.value;
  const responseHeaders = {};
  if (args.response) for (const h of args.response.headers.members) if (/retry-after|content-type/i.test(h.key)) responseHeaders[h.key] = h.value;
  records.push({name: args.item.name, method: args.request.method, url: args.request.url.toString(), request_headers: redact(headers),
    request: redact(body), status: args.response && args.response.code, status_text: args.response && args.response.status,
    response_time_ms: args.response && args.response.responseTime, response_headers: responseHeaders, response: redact(response),
    error: err ? redact(String(err)) : null});
});
