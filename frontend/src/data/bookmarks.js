export const bookmarkKey = 'interview_ai_bookmarks';

export function claimBookmarks(userId) {
  // Claim guest bookmarks only after an explicit sign-in in this browser.
  try {
    const guest = bookmarkKey;
    const key = guest + ':' + userId;
    const saved = JSON.parse(localStorage.getItem(guest) || '[]');
    if (Array.isArray(saved) && saved.length) {
      const existing = JSON.parse(localStorage.getItem(key) || '[]');
      localStorage.setItem(key, JSON.stringify([...new Set([...existing, ...saved])]));
      localStorage.removeItem(guest);
    }
  } catch { /* Bookmarks are optional when storage is restricted. */ }
}
