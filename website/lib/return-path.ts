/** Only a path on this website is a valid target after the sign-in. */
export function safeReturnPath(next: string | null | undefined): string {
  if (!next || !/^\/(?![/\\])/.test(next) || /[\\\x00-\x1f]/.test(next)) return "/workspace";
  return /^\/sign-(in|up)\b/.test(next) ? "/workspace" : next;
}

export function signInPath(from: string): string {
  return `/sign-in?next=${encodeURIComponent(safeReturnPath(from))}`;
}
