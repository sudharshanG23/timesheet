export function FieldError({ message }: { message?: string | null }) {
    if (!message) return null;
    return (
        <p className="text-xs text-red-500 mt-1">{message}</p>
    );
}

/** Returns red-border class when there's an error, empty string otherwise */
export function errBorder(hasError: boolean) {
    return hasError ? " border-red-500 focus:border-red-500" : "";
}
