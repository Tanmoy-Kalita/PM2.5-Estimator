// Keep UI diagnostics separate from the portable prediction and CSV formats.
const runs = new WeakMap();
export const runFor = (result) => runs.get(result);
export function remember(result, info) {
  runs.set(result, info);
  return result;
}

export function leaf(tree, x, steps) {
  let t = tree;
  while (Array.isArray(t)) {
    const i = t[0],
      value = Math.fround(x[i]),
      threshold = t[1],
      left = value <= threshold;
    if (steps) steps.push({ i, value, threshold, left });
    t = t[left ? 2 : 3];
  }
  return t;
}
export function evaluate(m, x) {
  let y = m.bias;
  if (m.type === "ridge")
    m.weights.forEach((w, i) => {
      y += w * x[i];
    });
  else for (const tree of m.trees) y += leaf(tree, x);
  return Math.max(0, y);
}

// One timed run produces the value shown. Short runs can land within one
// browser clock tick. Only benchmark the selected result, never every CSV row.
export function measureModel(model, values) {
  const x = model.order.map((k) => values[k]);
  const start = performance.now();
  const estimate = evaluate(model, x);
  const elapsed = performance.now() - start;
  return { estimate, model, x, elapsed };
}
export function benchmark(run, now = () => performance.now()) {
  if (!run?.model || run.elapsed > 0) return null;
  const count = 512;
  let y = 0;
  const start = now();
  for (let i = 0; i < count; i++) y += evaluate(run.model, run.x);
  const duration = now() - start;
  if (!Number.isFinite(y)) throw Error("Invalid benchmark.");
  return { count, mean: duration / count };
}
export function timing(ms) {
  if (!ms) return "Below timer resolution";
  if (ms < 0.01) return (ms * 1000).toFixed(2) + " µs";
  return ms.toFixed(2) + " ms";
}
export function inspectTree(run, index) {
  const steps = [];
  const change = leaf(run.model.trees[index], run.x, steps);
  return { steps, change };
}
export function breakdown(run) {
  if (!run.model)
    return { start: run.start, change: run.terms.reduce((a, b) => a + b, 0) };
  const { model, x } = run;
  const change =
    model.type === "ridge"
      ? model.weights.reduce((a, w, i) => a + w * x[i], 0)
      : model.trees.reduce((a, t) => a + leaf(t, x), 0);
  return { start: model.bias, change };
}
