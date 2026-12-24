/** Helpers for putting text from the API, the model or the web into HTML strings. */

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => ENTITIES[c]);
}

/** An escaped http(s) link, or '' for anything else, such as javascript: addresses. */
export function safeUrl(value) {
    try {
        const url = new URL(String(value ?? ''));
        return url.protocol === 'https:' || url.protocol === 'http:' ? escapeHtml(url.href) : '';
    } catch {
        return '';
    }
}

/** One entry of the "sources" list under an assistant answer. */
export function sourceItemHtml(source) {
    const title = `<strong>${escapeHtml(source.title)}</strong>`;
    const origin = escapeHtml(source.source);
    const url = safeUrl(source.url);

    if (url) {
        const date = source.date ? ` · <span class="source-date">${escapeHtml(source.date)}</span>` : '';
        return `🌐 <a href="${url}" target="_blank" rel="noopener noreferrer" class="chat-web-source-link" title="Open external article in new tab">${title} ↗</a> <span class="source-sub">(${origin}${date})</span>`;
    }

    const relevance = source.relevance ? Math.round(source.relevance * 100) : 85;
    return `• ${title} <span class="source-sub">(${origin} · ${relevance}% relevance)</span>`;
}
