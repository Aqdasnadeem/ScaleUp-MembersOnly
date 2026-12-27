/** How many rejected rows the upload result card shows: up to the chosen limit, never more than have arrived.
 *  Derived on every render, because the rows arrive after the card is first mounted (the job is still pending then). */
export function shownRejectedRows(limit: number, storedCount: number): number {
  return Math.min(limit, storedCount);
}
