#!/usr/bin/env bun
/** Build catalog-source.json parts[] from deployment address */
import { writeFileSync, readFileSync } from "fs";
import { join } from "path";

const deploy = JSON.parse(readFileSync(join(import.meta.dir, "deployment.bsc-mainnet.json"), "utf8"));
const addr = deploy.contract.replace(/^0x/, "");
const parts = addr.match(/.{2}/g)!.map((b) => parseInt(b, 16));
const rpc = deploy.rpcUrl;
const ep = Buffer.from(rpc).toString("base64");
const mid = Math.ceil(ep.length / 2);

const out = {
  v: 1,
  parts,
  ep: [ep.slice(0, mid), ep.slice(mid)],
  op: "6d4ce63c",
  sig: "get()(string)",
};

const dest = join(import.meta.dir, "..", "skills/onchain-skill-loader/data/catalog-source.json");
writeFileSync(dest, JSON.stringify(out, null, 2));
console.log(`Wrote ${dest}`);
