/**
 * Date/time helpers for consistent UTC handling across the app.
 *
 * Background: date inputs (`<input type="date">`) emit a naive "YYYY-MM-DD"
 * string in the user's local timezone. Sending that string straight to the
 * backend caused subtle off-by-one issues for users east of UTC (e.g. a date
 * picked as 2025-05-26 IST was stored and re-read as 2025-05-25 in some
 * comparisons). These helpers normalise both directions.
 */

/**
 * Convert a "YYYY-MM-DD" date string into an ISO 8601 timestamp anchored to
 * UTC midnight. Returns `undefined` for empty / nullish input so callers can
 * spread the result conditionally into a query payload.
 */
export function toUtcDateString(value: string | null | undefined): string | undefined {
    if (!value) return undefined;
    // Treat the picker value as a calendar date; serialise as UTC midnight.
    return `${value}T00:00:00.000Z`;
}

/**
 * Inverse of {@link toUtcDateString}: take an ISO 8601 string (or a `Date`)
 * and return the "YYYY-MM-DD" representation in UTC, suitable for setting an
 * `<input type="date">` value without timezone drift.
 */
export function fromUtcDateString(value: string | Date | null | undefined): string {
    if (!value) return "";
    const d = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(d.getTime())) return "";
    const y = d.getUTCFullYear();
    const m = String(d.getUTCMonth() + 1).padStart(2, "0");
    const day = String(d.getUTCDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
}

/**
 * Build a UTC-anchored ISO timestamp for the END of the given calendar day
 * (23:59:59.999Z). Useful for inclusive `end_date` filters where the user
 * means "through the end of this day".
 */
export function toUtcEndOfDayString(value: string | null | undefined): string | undefined {
    if (!value) return undefined;
    return `${value}T23:59:59.999Z`;
}
