// The product's own data source. Here: invented numbers, a switch that breaks the connection, and a count of the requests.
export interface Sample { at: string; now: string; cpu: number; memory: number; disk: number }
export const source = { broken: false, calls: 0, cpu: 34, memory: 58, running: true };
const wander = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v + (Math.random() - 0.5) * 6));

export async function readSample(): Promise<Sample> {
  source.calls++;
  await new Promise(done => setTimeout(done, 40));
  if (source.broken) throw new Error('sample: connection lost');
  source.cpu = wander(source.cpu, 12, 70); source.memory = wander(source.memory, 45, 72);
  const time = new Date().toISOString();                          // a real product sends both times from the server
  return { at: time, now: time, cpu: source.cpu, memory: source.memory, disk: 81 };
}
/** A change, then a second question: what is the state now? Only that answer is a success. */
export async function restart(): Promise<string> {
  await new Promise(done => setTimeout(done, 40));
  if (source.broken) throw new Error('sample: connection lost');
  return source.running ? 'running' : 'stopped';
}
