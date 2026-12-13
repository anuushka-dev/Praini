import { readFile } from "node:fs/promises";

const modules = ["mula", "lipi", "compiler", "lekha", "bytes", "x86_64", "elf"];

export async function readCompiler() {
  const parts = await Promise.all(modules.map(name =>
    readFile(new URL(name + ".prain", import.meta.url), "utf8"),
  ));
  return parts.join("\n");
}
