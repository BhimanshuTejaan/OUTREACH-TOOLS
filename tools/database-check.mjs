// Read-only production check. Outputs counts and one-way fingerprints, never credentials.
import { createClient } from '../apps/website/node_modules/@libsql/client/lib-esm/node.js';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
const client=createClient({url:process.env.TURSO_DATABASE_URL,authToken:process.env.TURSO_AUTH_TOKEN});
const rows=(await client.execute('SELECT id,token_hash,code_hash FROM devices ORDER BY id')).rows;
const fingerprints=rows.map(r=>createHash('sha256').update(JSON.stringify(r)).digest('hex')).sort();
const counts={};
for(const table of ['devices','local_jobs','scan_jobs','outreach_jobs']) counts[table]=Number((await client.execute(`SELECT COUNT(*) AS n FROM ${table}`)).rows[0].n);
const destination=new URL('../docs/database-baseline.json',import.meta.url);
if(process.argv.includes('--verify')) {
  const before=JSON.parse(await readFile(destination));
  if(!before.fingerprints.every(f=>fingerprints.includes(f))) throw Error('An existing device identity/code fingerprint changed');
  console.log(JSON.stringify({connection:'PASS',existing_device_identities_and_codes:'unchanged',counts}));
} else {
  await writeFile(destination,JSON.stringify({fingerprints,counts},null,2));
  console.log(JSON.stringify({connection:'PASS',counts,credentials_printed:false}));
}
client.close();
