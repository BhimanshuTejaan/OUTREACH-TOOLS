import "server-only";
import { queueDatabase } from "./queue-database";

// All credentials stay in the server runtime. No NEXT_PUBLIC secrets.
export const env = {
  get DB() { return queueDatabase(); },
  get APIFY_API_TOKEN() { return process.env.APIFY_API_TOKEN; },
  get LOCAL_PAIR_CODE() { return process.env.LOCAL_PAIR_CODE; },
  get LOCAL_WORKER_TOKEN() { return process.env.LOCAL_WORKER_TOKEN; },
};
