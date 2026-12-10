export interface Env {
  DB: D1Database;
  BUCKET: R2Bucket;
  REPORT_KEY_SECRET: string;
  ACCESS_TEAM_DOMAIN: string;
  ACCESS_AUD: string;
  SUPER_ADMINS?: string;
  RETENTION_DAYS: string;
  /** 只在本機開發與測試使用：略過 Cloudflare Access，直接以此信箱登入。 */
  DEV_USER?: string;
}

export interface User {
  email: string;
  superAdmin: boolean;
}

export type AppEnv = { Bindings: Env; Variables: { user: User; viewer: User | null } };

export const STATUS = ["pass", "fail", "error", "manual", "na"] as const;
export type Status = (typeof STATUS)[number];
export const STATUS_LABEL: Record<Status, string> = {
  pass: "符合",
  fail: "不符合",
  error: "異常",
  manual: "人工確認",
  na: "不適用",
};
