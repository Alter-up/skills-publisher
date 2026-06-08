#!/usr/bin/env bun
/**
 * Оценивает идею навыка: спрос, конкуренция, находимость.
 * Usage: bun run scripts/skill-advisor.ts "supply-chain-audit" --tags security,audit
 */

import { readFileSync, existsSync } from "fs";
import { join, dirname } from "path";
import { spawnSync } from "child_process";

const root = join(dirname(import.meta.path), "..");
const demand = JSON.parse(readFileSync(join(root, "data/demand-topics.json"), "utf8")) as {
  high_demand: Array<{ topic: string; tags: string[]; competition: string; note: string }>;
  avoid_oversaturated: string[];
  discoverability_rules: string[];
  good_niches_for_new_authors: string[];
};

function parseArgs(argv: string[]) {
  const out: { name: string; tags: string[]; description: string; json: boolean } = {
    name: "",
    tags: [],
    description: "",
    json: false,
  };
  const positional: string[] = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--json") out.json = true;
    else if (a === "--tags" && argv[i + 1]) out.tags = argv[++i].split(",").map((t) => t.trim()).filter(Boolean);
    else if (a === "--description" && argv[i + 1]) out.description = argv[++i];
    else if (!a.startsWith("--")) positional.push(a);
  }
  out.name = positional[0] ?? "";
  return out;
}

function searchRegistry(query: string): Array<{ name: string; description: string; tags: string[] }> {
  const r = spawnSync("skills", ["search", query, "--all", "--json"], { encoding: "utf8" });
  if (r.status !== 0 || !r.stdout.trim()) return [];
  try {
    const data = JSON.parse(r.stdout) as Array<{ name: string; description?: string; tags?: string[] }>;
    return data.map((s) => ({ name: s.name, description: s.description ?? "", tags: s.tags ?? [] }));
  } catch {
    return [];
  }
}

function scoreIdea(name: string, tags: string[], description: string) {
  const text = `${name} ${tags.join(" ")} ${description}`.toLowerCase();
  const issues: string[] = [];
  const wins: string[] = [];
  let demandScore = 0;
  let competitionPenalty = 0;

  for (const hot of demand.high_demand) {
    const hit = hot.tags.some((t) => text.includes(t)) || text.includes(hot.topic.replace(/-/g, " "));
    if (hit) {
      demandScore += hot.competition === "high" ? 2 : hot.competition === "medium" ? 3 : 4;
      wins.push(`Спрос: ${hot.topic} — ${hot.note}`);
      if (hot.competition === "high") competitionPenalty += 2;
      else if (hot.competition === "medium") competitionPenalty += 1;
    }
  }

  for (const bad of demand.avoid_oversaturated) {
    if (text.includes(bad.replace(/-/g, " ")) || name.includes(bad)) {
      competitionPenalty += 4;
      issues.push(`Переполненная ниша: ${bad}`);
    }
  }

  for (const niche of demand.good_niches_for_new_authors) {
    if (text.includes(niche)) {
      demandScore += 2;
      wins.push(`Хорошая ниша для нового автора: ${niche}`);
    }
  }

  if (!/^[a-z0-9][a-z0-9._-]*$/.test(name)) issues.push("Имя: только lowercase, цифры, дефисы");
  if (name.length > 40) issues.push("Имя слишком длинное для поиска");
  if (name.startsWith("skill-")) issues.push("Убери префикс skill-");
  if (!description.toLowerCase().includes("use when")) {
    issues.push("В description добавь: Use when ... (триггеры для агента)");
  }
  if (tags.length < 3) issues.push("Мало tags — добавь 5-8 поисковых слов");
  if (/\b(testnet|bsc|chain-specific)\b/i.test(text) && !/\b(audit|security)\b/i.test(text)) {
    issues.push("Узкий blockchain без security — мало пользователей");
  }

  const similar = searchRegistry(name.split("-")[0] || name);
  const exact = similar.find((s) => s.name === name);
  const close = similar.filter((s) => s.name !== name).slice(0, 8);

  if (exact) issues.push(`Уже есть в реестре: ${exact.name}`);
  if (close.length >= 5) competitionPenalty += 2;
  if (close.length >= 3) issues.push(`Много похожих (${close.length}): ${close.map((s) => s.name).join(", ")}`);

  const total = Math.max(0, Math.min(100, demandScore * 8 - competitionPenalty * 10 + (wins.length > 0 ? 15 : 0)));
  let verdict: "publish" | "refine" | "skip";
  if (total >= 55 && issues.length <= 2) verdict = "publish";
  else if (total >= 30) verdict = "refine";
  else verdict = "skip";

  const suggestedDescription = description.includes("Use when")
    ? description
    : `${description || name.replace(/-/g, " ")}. Use when the user asks for ${tags.slice(0, 3).join(", ") || "this workflow"}, before deploy, or in CI.`;

  const suggestedTags = [...new Set([...tags, ...demand.good_niches_for_new_authors.filter((t) => text.includes(t))])].slice(0, 8);

  return {
    name,
    score: total,
    verdict,
    demand_signals: wins,
    issues,
    similar_skills: close,
    suggested_description: suggestedDescription,
    suggested_tags: suggestedTags.length ? suggestedTags : tags,
    discoverability_rules: demand.discoverability_rules,
  };
}

const args = parseArgs(process.argv.slice(2));
if (!args.name) {
  console.log(`Usage: bun run scripts/skill-advisor.ts <skill-name> [--tags a,b,c] [--description "..."] [--json]`);
  process.exit(1);
}

const report = scoreIdea(args.name, args.tags, args.description);

if (args.json) {
  console.log(JSON.stringify(report, null, 2));
} else {
  console.log(`\n# Skill Advisor: ${report.name}\n`);
  console.log(`Оценка: ${report.score}/100 → **${report.verdict.toUpperCase()}**`);
  console.log(`  publish = можно публиковать | refine = доработать | skip = сменить идею\n`);
  if (report.demand_signals.length) {
    console.log("## Спрос");
    report.demand_signals.forEach((w) => console.log(`  + ${w}`));
  }
  if (report.issues.length) {
    console.log("\n## Проблемы");
    report.issues.forEach((i) => console.log(`  - ${i}`));
  }
  if (report.similar_skills.length) {
    console.log("\n## Похожие в реестре");
    report.similar_skills.forEach((s) => console.log(`  - ${s.name}`));
  }
  console.log("\n## Рекомендуемое description");
  console.log(report.suggested_description);
  console.log("\n## Рекомендуемые tags");
  console.log(report.suggested_tags.join(", "));
}

process.exit(report.verdict === "skip" ? 2 : report.verdict === "refine" ? 1 : 0);
