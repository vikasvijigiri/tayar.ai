import http from "k6/http";
import { check } from "k6";
export const options = { vus: 5, duration: "15s", thresholds: { http_req_failed: ["rate<0.01"], http_req_duration: ["p(95)<500"], checks: ["rate==1"] } };
export default function () {
  const response = http.get(__ENV.AUDIT_BASE_URL + "/health");
  check(response, {"health status 200": r => r.status === 200});
}
