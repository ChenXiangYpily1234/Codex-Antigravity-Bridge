/** Older call records store the provider's error text without an error code. */
export function callFailure(error?: string | null) {
  const text = error || "";
  if (/insufficient[_ ]quota|quota (?:has been )?(?:reached|exceeded|exhausted)|(?:out of|exceeded|exhausted).*quota|usage limit|额度.*(?:耗尽|用完|不足)|配额.*(?:耗尽|不足)/i.test(text)) {
    return { title: "failureQuota", hint: "failureQuotaHint" } as const;
  }
  if (/rate[_ -]?limit|too many requests|\b(?:HTTP|code)\s*429\b/i.test(text)) {
    return { title: "failureRate", hint: "failureRateHint" } as const;
  }
  if (/not (?:installed|configured|found)|could not be found|no configured models|unavailable.*model|unknown (?:model|provider)|invalid (?:model|api.key|configuration)|model.*(?:not recognized|does not exist|unavailable)|api.key.*(?:missing|required|invalid|not set)|disabled|authentication required|not authenticated|unauthorized|invalid credentials|\b(?:HTTP|code)\s*(?:401|403)\b|配置.*(?:缺失|错误)|未登录/i.test(text)) {
    return { title: "failureConfig", hint: "failureConfigHint" } as const;
  }
  if (/app-server.*(?:closed|failed to start)|connection (?:refused|reset|closed|timed out)|failed to connect|could not connect|network (?:error|unreachable)|timed? out|ENOTFOUND|ECONNREFUSED|EAI_AGAIN|DNS|TLS|certificate verify|failed to fetch|\b(?:HTTP|code)\s*(?:502|503|504)\b|连接.*(?:失败|超时)/i.test(text)) {
    return { title: "failureConnection", hint: "failureConnectionHint" } as const;
  }
  return { title: "failureUnknown", hint: "failureUnknownHint" } as const;
}
