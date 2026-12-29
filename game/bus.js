// Named events between subsystems. A listener that throws is reported and never stops the others.
export function createBus() {
  const lists = new Map();
  const bus = {
    /** Returns a function that removes the listener. */
    on(name, fn) {
      if (!lists.has(name)) lists.set(name, new Set());
      lists.get(name).add(fn);
      return () => lists.get(name).delete(fn);
    },
    once(name, fn) {
      const off = bus.on(name, data => { off(); fn(data); });
      return off;
    },
    /** Returns data, so a sender can read what listeners changed in it (for example `handled`). */
    emit(name, data = {}) {
      for (const fn of [...lists.get(name) ?? []]) try { fn(data); } catch (error) { console.error('Listener for ' + name, error); }
      return data;
    }
  };
  return bus;
}
