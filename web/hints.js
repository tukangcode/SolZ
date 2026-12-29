// Breadth-first search over the 512 states. Return the first move of a shortest solution.
self.onmessage = ({data: {state, masks}}) => {
  const queue = [[state, null]];
  const seen = new Set([state]);
  for (const [board, first] of queue) {
    if (board === 511) {
      self.postMessage({state, first});
      return;
    }
    for (const [i, mask] of masks.entries()) {
      const next = board ^ mask;
      if (!seen.has(next)) {
        seen.add(next);
        queue.push([next, first ?? i]);
      }
    }
  }
};
