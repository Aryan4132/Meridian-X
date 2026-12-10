"""Browser DOM & Set-of-Marks script constants for Playwright evaluation."""

INTERACTIVE_ELEMENTS_SCRIPT = """
() => {
    const items = [];
    let idx = 1;

    function collectInteractive(root) {
        const selector = 'button, a[href], input, textarea, select, [role="button"], [role="link"], [role="textbox"], [onclick]';
        const elements = root.querySelectorAll(selector);
        elements.forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 2 && rect.height > 2 &&
                rect.bottom >= 0 && rect.top <= window.innerHeight &&
                rect.right >= 0 && rect.left <= window.innerWidth) {
                const style = window.getComputedStyle(el);
                if (style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0') {
                    let text = (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || el.title || '').trim().replace(/\\s+/g, ' ');
                    text = text.substring(0, 100);

                    let sel = '';
                    if (el.id) {
                        sel = '#' + CSS.escape(el.id);
                    } else if (el.name) {
                        sel = `${el.tagName.toLowerCase()}[name="${CSS.escape(el.name)}"]`;
                    } else if (el.placeholder) {
                        sel = `${el.tagName.toLowerCase()}[placeholder*="${CSS.escape(el.placeholder)}"]`;
                    } else if (el.getAttribute('aria-label')) {
                        sel = `[aria-label="${CSS.escape(el.getAttribute('aria-label'))}"]`;
                    } else {
                        sel = el.tagName.toLowerCase();
                    }

                    items.push({
                        index: idx,
                        tag: el.tagName.toLowerCase(),
                        text: text,
                        selector: sel,
                        x: Math.round(rect.left + rect.width / 2),
                        y: Math.round(rect.top + rect.height / 2),
                        type: el.type || ''
                    });
                    idx++;
                }
            }
        });

        const allElements = root.querySelectorAll('*');
        allElements.forEach(node => {
            if (node.shadowRoot) {
                collectInteractive(node.shadowRoot);
            }
        });
    }

    collectInteractive(document);
    return items;
}
"""

HIGHLIGHT_ELEMENTS_SCRIPT = """
() => {
    function removeMarks(root) {
        root.querySelectorAll('.meridian-mark-badge').forEach(b => b.remove());
        root.querySelectorAll('.meridian-mark-outline').forEach(o => o.classList.remove('meridian-mark-outline'));
        root.querySelectorAll('*').forEach(n => {
            if (n.shadowRoot) removeMarks(n.shadowRoot);
        });
    }
    removeMarks(document);

    let style = document.getElementById('meridian-mark-style');
    if (!style) {
        style = document.createElement('style');
        style.id = 'meridian-mark-style';
        style.innerHTML = `
            .meridian-mark-outline { outline: 2px solid #ff5722 !important; outline-offset: 1px !important; }
            .meridian-mark-badge {
                background: #ff5722 !important;
                color: #ffffff !important;
                font-size: 11px !important;
                font-weight: 900 !important;
                font-family: monospace !important;
                padding: 1px 4px !important;
                border-radius: 3px !important;
                position: absolute !important;
                z-index: 2147483647 !important;
                pointer-events: none !important;
                box-shadow: 0 1px 4px rgba(0,0,0,0.5) !important;
            }
        `;
        document.head.appendChild(style);
    }

    let idx = 1;
    function highlightInRoot(root) {
        const selector = 'button, a[href], input, textarea, select, [role="button"], [role="link"], [role="textbox"], [onclick]';
        const elements = root.querySelectorAll(selector);
        elements.forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 2 && rect.height > 2 &&
                rect.bottom >= 0 && rect.top <= window.innerHeight &&
                rect.right >= 0 && rect.left <= window.innerWidth) {
                const style = window.getComputedStyle(el);
                if (style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0') {
                    el.classList.add('meridian-mark-outline');
                    el.setAttribute('data-meridian-index', String(idx));
                    const badge = document.createElement('span');
                    badge.className = 'meridian-mark-badge';
                    badge.innerText = `[${idx}]`;
                    badge.style.top = `${rect.top + window.scrollY}px`;
                    badge.style.left = `${rect.left + window.scrollX}px`;
                    document.body.appendChild(badge);
                    idx++;
                }
            }
        });

        root.querySelectorAll('*').forEach(n => {
            if (n.shadowRoot) highlightInRoot(n.shadowRoot);
        });
    }

    highlightInRoot(document);
    return idx - 1;
}
"""
