import { LightningElement, api, wire } from 'lwc';
import { getRecord, getRecordNotifyChange, updateRecord } from 'lightning/uiRecordApi';
import { getObjectInfo } from 'lightning/uiObjectInfoApi';
import { ShowToastEvent } from 'lightning/platformShowToastEvent';

const DEFAULT_MAX_LINES = 25;
const LINE_HEIGHT_PX = 20;
const MIN_HEIGHT_PX = 100;

/* ============================================================
   LDS / DML error formatter — handles the various shapes that
   updateRecord and the wire adapters can throw:
   - Array body (REST-style)
   - body.output.errors[] (DML validation / trigger errors)
   - body.output.fieldErrors{} (field-level errors)
   - body.message (single message)
   - error.message (plain Error)
   ============================================================ */
function formatLdsError(err) {
    if (!err) return 'Unknown error';
    if (Array.isArray(err.body)) {
        const msgs = err.body.map(e => e?.message).filter(Boolean);
        if (msgs.length) return msgs.join(', ');
    }
    const out = err.body?.output;
    if (out?.errors?.length) {
        return out.errors.map(e => e?.message).filter(Boolean).join(', ');
    }
    if (out?.fieldErrors && Object.keys(out.fieldErrors).length) {
        return Object.entries(out.fieldErrors)
            .flatMap(([field, errs]) => (errs || []).map(e => `${field}: ${e?.message}`))
            .filter(Boolean)
            .join(', ');
    }
    if (typeof err.body?.message === 'string' && err.body.message.length) {
        return err.body.message;
    }
    if (typeof err.message === 'string' && err.message.length) {
        return err.message;
    }
    return 'Unknown error';
}

/* ============================================================
   Markdown Parser (inlined — formerly markdownParser static resource)
   Supports: headings, bold, italic, strikethrough, code blocks,
   inline code, links, images, blockquotes, lists, tables,
   horizontal rules, checkboxes.
   ============================================================ */
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, function (m) { return map[m]; });
}

function parseBlockquotes(html) {
    const lines = html.split('\n');
    const result = [];
    let inBlockquote = false;
    let blockquoteContent = [];

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const match = line.match(/^>\s*(.*)$/);
        if (match) {
            if (!inBlockquote) {
                inBlockquote = true;
                blockquoteContent = [];
            }
            blockquoteContent.push(match[1]);
        } else {
            if (inBlockquote) {
                result.push('<blockquote>' + blockquoteContent.join('<br>') + '</blockquote>');
                inBlockquote = false;
                blockquoteContent = [];
            }
            result.push(line);
        }
    }
    if (inBlockquote) {
        result.push('<blockquote>' + blockquoteContent.join('<br>') + '</blockquote>');
    }
    return result.join('\n');
}

function parseLists(html) {
    const lines = html.split('\n');
    const result = [];
    let currentList = null;
    let listItems = [];
    let listType = null;

    function closeList() {
        if (currentList && listItems.length > 0) {
            const tag = listType === 'ol' ? 'ol' : 'ul';
            result.push('<' + tag + '>' + listItems.map(function (item) {
                return '<li>' + item + '</li>';
            }).join('') + '</' + tag + '>');
            listItems = [];
            currentList = null;
            listType = null;
        }
    }

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const ulMatch = line.match(/^[\-\*]\s+(.+)$/);
        const olMatch = line.match(/^\d+\.\s+(.+)$/);
        if (ulMatch) {
            if (listType !== 'ul') {
                closeList();
                listType = 'ul';
                currentList = 'ul';
            }
            listItems.push(ulMatch[1]);
        } else if (olMatch) {
            if (listType !== 'ol') {
                closeList();
                listType = 'ol';
                currentList = 'ol';
            }
            listItems.push(olMatch[1]);
        } else {
            closeList();
            result.push(line);
        }
    }
    closeList();
    return result.join('\n');
}

function parseTables(html) {
    const lines = html.split('\n');
    const result = [];
    let inTable = false;
    let tableRows = [];
    let headerRow = null;
    let alignments = [];

    function closeTable() {
        if (tableRows.length > 0 || headerRow) {
            let tableHtml = '<table>';
            if (headerRow) {
                tableHtml += '<thead><tr>';
                headerRow.forEach(function (cell, i) {
                    const align = alignments[i] ? ' style="text-align: ' + alignments[i] + ';"' : '';
                    tableHtml += '<th' + align + '>' + cell.trim() + '</th>';
                });
                tableHtml += '</tr></thead>';
            }
            if (tableRows.length > 0) {
                tableHtml += '<tbody>';
                tableRows.forEach(function (row) {
                    tableHtml += '<tr>';
                    row.forEach(function (cell, i) {
                        const align = alignments[i] ? ' style="text-align: ' + alignments[i] + ';"' : '';
                        tableHtml += '<td' + align + '>' + cell.trim() + '</td>';
                    });
                    tableHtml += '</tr>';
                });
                tableHtml += '</tbody>';
            }
            tableHtml += '</table>';
            result.push(tableHtml);
            tableRows = [];
            headerRow = null;
            alignments = [];
            inTable = false;
        }
    }

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        if (line.match(/^\|.*\|$/)) {
            const cells = line.slice(1, -1).split('|');
            if (line.match(/^\|[\s\-:]+\|$/)) {
                alignments = cells.map(function (cell) {
                    cell = cell.trim();
                    if (cell.startsWith(':') && cell.endsWith(':')) return 'center';
                    if (cell.endsWith(':')) return 'right';
                    if (cell.startsWith(':')) return 'left';
                    return null;
                });
                inTable = true;
            } else if (!inTable && !headerRow) {
                headerRow = cells;
            } else {
                tableRows.push(cells);
            }
        } else {
            closeTable();
            result.push(line);
        }
    }
    closeTable();
    return result.join('\n');
}

function wrapParagraphs(html) {
    const lines = html.split('\n');
    const result = [];
    let paragraph = [];
    let blockDepth = 0;

    function closeParagraph() {
        if (paragraph.length > 0) {
            const text = paragraph.join('<br>').trim();
            if (text) result.push('<p>' + text + '</p>');
            paragraph = [];
        }
    }

    // Matches opening or closing block-level tags on a (trimmed) line.
    const blockTag = /^<\/?(h[1-6]|ul|ol|li|blockquote|pre|table|thead|tbody|tfoot|tr|td|th|hr|p|div|figure|section)(\s|\/?>|$)/i;
    const openTag  = /^<([a-z][a-z0-9]*)[\s>]/i;
    const closeTag = /^<\/([a-z][a-z0-9]*)\s*>/i;

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const trimmed = line.trim();

        if (blockDepth > 0) {
            // Inside a multiline block — pass through and track nesting.
            result.push(line);
            const openM = trimmed.match(openTag);
            if (openM && !/\/>/.test(trimmed)) {
                const close = new RegExp('</' + openM[1] + '\\s*>', 'i');
                if (!close.test(trimmed)) blockDepth++;
            }
            const closeM = trimmed.match(closeTag);
            if (closeM) blockDepth = Math.max(0, blockDepth - 1);
            continue;
        }

        if (trimmed === '') {
            closeParagraph();
            continue;
        }

        if (blockTag.test(trimmed)) {
            closeParagraph();
            result.push(line);
            // Start tracking depth if this opening tag has no matching close on the same line.
            const openM = trimmed.match(openTag);
            if (openM && !/\/>/.test(trimmed)) {
                const close = new RegExp('</' + openM[1] + '\\s*>', 'i');
                if (!close.test(trimmed)) blockDepth = 1;
            }
            continue;
        }

        paragraph.push(line);
    }
    closeParagraph();
    return result.join('\n');
}

function parseMarkdown(markdown) {
    if (!markdown) return '';

    let html = markdown;
    html = html.replace(/\r\n/g, '\n');

    const codeBlocks = [];
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, function (match, lang, code) {
        const index = codeBlocks.length;
        const escapedCode = escapeHtml(code.trimEnd());
        const langClass = lang ? ' class="language-' + lang + '"' : '';
        codeBlocks.push('<pre><code' + langClass + '>' + escapedCode + '</code></pre>');
        return '%%CODEBLOCK' + index + '%%';
    });

    const inlineCodes = [];
    html = html.replace(/`([^`]+)`/g, function (match, code) {
        const index = inlineCodes.length;
        inlineCodes.push('<code>' + escapeHtml(code) + '</code>');
        return '%%INLINECODE' + index + '%%';
    });

    html = parseTables(html);
    html = html.replace(/^(\*{3,}|-{3,}|_{3,})\s*$/gm, '<hr>');

    html = html.replace(/^######\s+(.+)$/gm, '<h6>$1</h6>');
    html = html.replace(/^#####\s+(.+)$/gm, '<h5>$1</h5>');
    html = html.replace(/^####\s+(.+)$/gm, '<h4>$1</h4>');
    html = html.replace(/^###\s+(.+)$/gm, '<h3>$1</h3>');
    html = html.replace(/^##\s+(.+)$/gm, '<h2>$1</h2>');
    html = html.replace(/^#\s+(.+)$/gm, '<h1>$1</h1>');

    html = parseBlockquotes(html);
    html = parseLists(html);

    html = html.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g, function (match, alt, src, title) {
        const titleAttr = title ? ' title="' + escapeHtml(title) + '"' : '';
        return '<img src="' + escapeHtml(src) + '" alt="' + escapeHtml(alt) + '"' + titleAttr + '>';
    });

    html = html.replace(/\[([^\]]+)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g, function (match, text, href, title) {
        const titleAttr = title ? ' title="' + escapeHtml(title) + '"' : '';
        return '<a href="' + escapeHtml(href) + '"' + titleAttr + ' target="_blank" rel="noopener noreferrer">' + text + '</a>';
    });

    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/__([^_]+)__/g, '<strong>$1</strong>');
    html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    html = html.replace(/(?<![a-zA-Z0-9])_([^_]+)_(?![a-zA-Z0-9])/g, '<em>$1</em>');
    html = html.replace(/~~([^~]+)~~/g, '<del>$1</del>');

    html = html.replace(/\[x\]/gi, '<input type="checkbox" checked disabled>');
    html = html.replace(/\[\s?\]/g, '<input type="checkbox" disabled>');

    codeBlocks.forEach(function (block, index) {
        html = html.replace('%%CODEBLOCK' + index + '%%', block);
    });
    inlineCodes.forEach(function (code, index) {
        html = html.replace('%%INLINECODE' + index + '%%', code);
    });

    html = wrapParagraphs(html);
    return html;
}

export default class ScFieldEditor extends LightningElement {
    @api recordId;
    @api fieldAPIName;
    @api maxLines = DEFAULT_MAX_LINES;
    @api defaultViewMode = 'richtext';
    @api hideDivider = false;
    @api supportedModes = 'richtext,source,markdown';
    @api mediaLibraryUrl = '/lightning/o/s_c__Media__c/home';

    isEditing = false;
    viewMode = 'richtext'; // 'richtext', 'source', or 'markdown'
    _parsedModes = ['richtext', 'source', 'markdown'];
    isFullscreen = false;
    maxHeight = DEFAULT_MAX_LINES * LINE_HEIGHT_PX;
    editHeight = 300;
    fieldValue = '';
    draftValue = '';
    objectApiName;
    fieldLabel = '';
    fieldHelpText = '';
    isLoading = true;
    hasBackup = false;
    backupValue = '';
    showComparisonModal = false;

    // Error / permission state
    error;              // Fatal load error (replaces edit UI entirely)
    saveError;          // Last save failure — shown inline near the field
    canEdit = false;    // FLS updateable && object updateable
    fieldAccessible = false; // Field exists & user has read access

    // Sequencing flags
    isSaving = false;          // true while updateRecord is in flight; disables Save/Cancel

    // Resize state
    isResizing = false;
    startY = 0;
    startHeight = 0;
    boundHandleResize = null;
    boundHandleResizeEnd = null;

    // ---------- Storage keys ----------
    get storageKey() {
        return `scFieldEditor_${this.recordId}_${this.fieldAPIName}`;
    }

    get preferencesKey() {
        return `scFieldEditor_prefs_${this.fieldAPIName}`;
    }

    get backupKey() {
        return `scFieldEditor_backup_${this.recordId}_${this.fieldAPIName}`;
    }

    get saveErrorKey() {
        return `scFieldEditor_saveError_${this.recordId}_${this.fieldAPIName}`;
    }

    // ---------- Lifecycle ----------
    connectedCallback() {
        this.maxHeight = (this.maxLines || DEFAULT_MAX_LINES) * LINE_HEIGHT_PX;
        this._parsedModes = this.parseSupportedModes();
        this.loadPreferences();
        this.checkForBackup();
        this.loadSaveError();
        this.boundHandleResize = this.handleResize.bind(this);
        this.boundHandleResizeEnd = this.handleResizeEnd.bind(this);
        if (!document.getElementById('rtr-global-styles')) {
            const style = document.createElement('style');
            style.id = 'rtr-global-styles';
            style.textContent = '.rtr-fullscreen-open { overflow: hidden !important; }';
            document.head.appendChild(style);
        }
    }

    renderedCallback() {
        this.template.host.style.setProperty('--rtr-editor-height', `${this.editHeight}px`);
        if (this.isMarkdownView) {
            this.renderMarkdownContent();
        }
    }

    renderMarkdownContent() {
        const value = this.isEditing ? this.draftValue : this.fieldValue;
        const htmlContent = parseMarkdown(value || '');
        this.template.querySelectorAll('.markdown-content').forEach(c => { c.innerHTML = htmlContent; });

        if (this.showComparisonModal) {
            const current = this.template.querySelector('.comparison-markdown-current');
            if (current) current.innerHTML = parseMarkdown(this.fieldValue || '');
            const backup = this.template.querySelector('.comparison-markdown-backup');
            if (backup) backup.innerHTML = parseMarkdown(this.backupValue || '');
        }
    }

    // ---------- Reactive params for wires ----------
    // Normalize field API name to ensure we only use the field segment (no ObjectApiName prefix)
    get normalizedFieldApiName() {
        if (!this.fieldAPIName) return null;
        const parts = this.fieldAPIName.split('.');
        return parts.length > 1 ? parts[parts.length - 1] : this.fieldAPIName;
    }

    // Wire 3 only fires once Wire 1 + Wire 2 confirm the field is accessible.
    get fieldsToFetch() {
        if (!this.fieldAccessible || !this.objectApiName || !this.normalizedFieldApiName) {
            return undefined;
        }
        return [`${this.objectApiName}.${this.normalizedFieldApiName}`];
    }

    // ---------- Wire 1: discover objectApiName from record (lightweight) ----------
    @wire(getRecord, { recordId: '$recordId', layoutTypes: ['Compact'], modes: ['View'] })
    wiredCompactRecord({ data, error }) {
        if (data) {
            this.objectApiName = data.apiName;
            // Wire 2 will set/clear errors related to field access from here on.
            if (this.error && this.error.startsWith('Could not load record')) {
                this.error = null;
            }
        } else if (error) {
            this.error = `Could not load record: ${formatLdsError(error)}`;
            this.isLoading = false;
        }
    }

    // ---------- Wire 2: object info — field metadata & permissions ----------
    @wire(getObjectInfo, { objectApiName: '$objectApiName' })
    wiredObjectInfo({ data, error }) {
        if (data) {
            const fieldName = this.normalizedFieldApiName;
            const fieldInfo = fieldName ? data.fields?.[fieldName] : undefined;

            if (!fieldInfo) {
                this.error = `Field "${this.fieldAPIName}" is not accessible on ${this.objectApiName}. It may not exist, or you may not have permission to view it.`;
                this.fieldAccessible = false;
                this.canEdit = false;
                this.isLoading = false;
            } else {
                this.fieldLabel = fieldInfo.label || fieldName;
                this.fieldHelpText = fieldInfo.inlineHelpText || '';
                this.fieldAccessible = true;
                this.canEdit = !!(fieldInfo.updateable && data.updateable);
                this.error = null;
            }
        } else if (error) {
            this.error = `Could not load object info: ${formatLdsError(error)}`;
            this.fieldAccessible = false;
            this.canEdit = false;
            this.isLoading = false;
        }
    }

    // ---------- Wire 3: actual field value (respects FLS, ignores layout) ----------
    @wire(getRecord, { recordId: '$recordId', fields: '$fieldsToFetch' })
    wiredRecord({ data, error }) {
        // Don't let a wire refresh stomp the user's in-progress edit.
        if (this.isSaving) return;

        if (data) {
            const fieldName = this.normalizedFieldApiName;
            const fieldData = data.fields?.[fieldName];
            if (fieldData !== undefined) {
                const incoming = fieldData.value ?? '';
                this.fieldValue = incoming;
                // Only sync the draft from the server when the user isn't
                // actively editing — otherwise we'd erase their typed work.
                if (!this.isEditing) {
                    this.draftValue = incoming;
                }
            }
            if (this.error && this.error.startsWith('Failed to load field value')) {
                this.error = null;
            }
            this.isLoading = false;
        } else if (error) {
            this.error = `Failed to load field value: ${formatLdsError(error)}`;
            this.isLoading = false;
        }
    }

    // ---------- Getters ----------
    get displayValue() {
        return this.isEditing ? this.draftValue : this.fieldValue;
    }

    get isNotLoading() { return !this.isLoading; }
    get isNotEditing() { return !this.isEditing; }
    get isNotComparisonStacked() { return !this.isComparisonStacked; }
    get showDivider() { return !this.hideDivider; }
    get canToggleView() { return this._parsedModes.length > 1; }

    get isRichtextView() {
        return this.viewMode === 'richtext';
    }

    get isSourceView() {
        return this.viewMode === 'source';
    }

    get isMarkdownView() {
        return this.viewMode === 'markdown';
    }

    get viewModeIconName() {
        if (this.viewMode === 'richtext') return 'utility:preview';
        if (this.viewMode === 'source') return 'utility:text';
        return 'utility:snippet';
    }

    get viewModeLabel() {
        if (this.viewMode === 'richtext') return 'Rich Text';
        if (this.viewMode === 'source') return 'Plain Text';
        return 'Markdown';
    }

    get viewModeTooltip() {
        if (this.viewMode === 'richtext') return 'Switch to Plain Text View';
        if (this.viewMode === 'source') return 'Switch to Markdown View';
        return 'Switch to Rich Text View';
    }

    get contentHeightStyle() {
        if (this.isEditing) {
            return `height: ${this.editHeight}px; min-height: ${MIN_HEIGHT_PX}px;`;
        }
        return `max-height: ${this.maxHeight}px;`;
    }

    get editContentHeightStyle() {
        return `height: ${this.editHeight}px; min-height: ${MIN_HEIGHT_PX}px;`;
    }

    get hasHelpText() {
        return this.fieldHelpText && this.fieldHelpText.length > 0;
    }

    get hasError() {
        return !!this.error;
    }

    get hasSaveError() {
        return !!this.saveError;
    }

    get readOnlyTooltip() {
        return 'You do not have permission to edit this field';
    }

    get fullscreenEditorStyle() {
        return 'height: calc(100vh - 140px); display: flex; flex-direction: column;';
    }

    get comparisonModalSize() {
        if (typeof window !== 'undefined' && window.innerWidth < 768) {
            return 'stacked';
        }
        return 'side-by-side';
    }

    get isComparisonStacked() {
        return this.comparisonModalSize === 'stacked';
    }

    get comparisonContainerClass() {
        return this.isComparisonStacked ? 'comparison-container stacked' : 'comparison-container side-by-side';
    }

    get richtextFormats() {
        return ['size', 'bold', 'italic', 'underline', 'strike', 'list', 'indent', 'align', 'link', 'clean'];
    }

    get showMediaLibraryButton() {
        return !!(this.mediaLibraryUrl && this.isRichtextView);
    }

    get showMarkdownHelpButton() {
        return this.isMarkdownView;
    }

    // ---------- Event handlers ----------
    handleEdit() {
        if (!this.canEdit) return;
        this.isEditing = true;
        if (this.hasBackup && this.backupValue) {
            this.draftValue = this.backupValue;
        } else {
            this.draftValue = this.fieldValue;
        }
    }

    handleCancel() {
        this.isEditing = false;
        this.draftValue = this.fieldValue;
        this.saveError = null;
        this.clearPersistedSaveError();
        this.clearBackup();
    }

    handleChange(event) {
        this.draftValue = event.detail?.value ?? event.target?.value ?? '';
        this.saveBackup();
        // Force the markdown preview to update synchronously after the DOM
        // settles. renderedCallback handles this on the next render too, but
        // direct invocation guarantees the preview tracks each keystroke.
        if (this.isMarkdownView) {
            Promise.resolve().then(() => this.renderMarkdownContent());
        }
    }

    async handleSave() {
        if (!this.canEdit) {
            const msg = this.readOnlyTooltip;
            this.saveError = msg;
            this.showError(msg);
            return;
        }

        const fieldName = this.normalizedFieldApiName;
        if (!fieldName) {
            const msg = 'Invalid field API name';
            this.saveError = msg;
            this.showError(msg);
            return;
        }

        const fields = {
            Id: this.recordId,
            [fieldName]: this.draftValue
        };

        this.isSaving = true;
        try {
            // updateRecord returns the saved Record, including the canonical
            // (possibly sanitized) value Salesforce actually stored.
            const result = await updateRecord({ fields });
            const savedValue = result?.fields?.[fieldName]?.value ?? this.draftValue;
            const wasSanitized = savedValue !== this.draftValue;

            this.fieldValue = savedValue;
            this.draftValue = savedValue;
            this.isEditing = false;
            this.hasBackup = false;
            this.backupValue = '';
            this.clearBackup();
            this.saveError = null;
            this.clearPersistedSaveError();
            this.isSaving = false;

            // Refresh LDS caches everywhere else on the page.
            getRecordNotifyChange([{ recordId: this.recordId }]);

            if (wasSanitized) {
                this.showWarning('Saved — Salesforce modified some content during save (e.g., stripped unsupported tags or attributes). The displayed value reflects what was stored.');
            } else {
                this.showSuccess('Record updated successfully');
            }

            if (this.isFullscreen) {
                this.handleCloseFullscreen();
            }
        } catch (err) {
            this.isSaving = false;
            const msg = formatLdsError(err);
            this.saveError = msg;
            this.persistSaveError(msg);
            console.error('Error saving record:', err);
            this.showError('Save failed: ' + msg);
        }
    }

    handleDismissSaveError() {
        this.saveError = null;
        this.clearPersistedSaveError();
    }

    handleToggleView() {
        const modes = this._parsedModes;
        const idx = modes.indexOf(this.viewMode);
        this.viewMode = modes[(idx + 1) % modes.length];
        this.savePreferences();
    }

    handleOpenMediaLibrary() {
        if (this.mediaLibraryUrl) {
            window.open(this.mediaLibraryUrl, '_blank', 'noopener,noreferrer');
        }
    }

    handleOpenMarkdownHelp() {
        window.open('https://support.storeconnect.com/article/how-to-use-markdown', '_blank', 'noopener,noreferrer');
    }

    handleFullscreen() {
        this.isFullscreen = true;
        document.body.classList.add('rtr-fullscreen-open');
    }

    handleCloseFullscreen() {
        this.isFullscreen = false;
        document.body.style.overflow = 'auto';
    }

    handleBackupClick() {
        this.showComparisonModal = true;
    }

    handleCloseComparison() {
        this.showComparisonModal = false;
    }

    handleLoadBackup() {
        this.draftValue = this.backupValue;
        this.showComparisonModal = false;
        if (!this.isEditing) {
            this.isEditing = true;
        }
    }

    handleDiscardBackup() {
        this.hasBackup = false;
        this.backupValue = '';
        this.clearBackup();
        this.saveError = null;
        this.clearPersistedSaveError();
        this.showComparisonModal = false;
        this.draftValue = this.fieldValue;
    }

    // ---------- Resize ----------
    handleResizeStart(event) {
        event.preventDefault();
        event.stopPropagation();

        this.isResizing = true;
        this.startY = event.clientY || event.touches?.[0]?.clientY;
        this.startHeight = this.editHeight;

        document.addEventListener('mousemove', this.boundHandleResize);
        document.addEventListener('mouseup', this.boundHandleResizeEnd);
        document.addEventListener('touchmove', this.boundHandleResize);
        document.addEventListener('touchend', this.boundHandleResizeEnd);

        document.body.classList.add('richtext-resizing');
    }

    handleResize(event) {
        if (!this.isResizing) return;
        const clientY = event.clientY || event.touches?.[0]?.clientY;
        const deltaY = clientY - this.startY;
        const newHeight = Math.max(MIN_HEIGHT_PX, this.startHeight + deltaY);
        this.editHeight = newHeight;
        this.template.host.style.setProperty('--rtr-editor-height', `${this.editHeight}px`);
    }

    handleResizeEnd() {
        if (this.isResizing) {
            this.isResizing = false;
            this.savePreferences();
            document.removeEventListener('mousemove', this.boundHandleResize);
            document.removeEventListener('mouseup', this.boundHandleResizeEnd);
            document.removeEventListener('touchmove', this.boundHandleResize);
            document.removeEventListener('touchend', this.boundHandleResizeEnd);
            document.body.classList.remove('richtext-resizing');
        }
    }

    parseSupportedModes() {
        const valid = ['richtext', 'source', 'markdown'];
        const raw = (this.supportedModes || '').split(',').map(s => this.normalizeViewMode(s.trim())).filter(s => valid.includes(s));
        return raw.length ? [...new Set(raw)] : valid;
    }

    // Normalizes App Builder-friendly labels ('Rich Text', 'Plain Text', 'Markdown')
    // and raw internal codes to the three canonical values used by viewMode getters.
    normalizeViewMode(val) {
        if (!val) return 'richtext';
        const v = val.toLowerCase().replace(/[\s_-]+/g, '');
        if (v === 'source' || v === 'plaintext') return 'source';
        if (v === 'markdown' || v === 'mixed') return 'markdown';
        return 'richtext';
    }

    // ---------- LocalStorage ----------
    loadPreferences() {
        try {
            const prefs = localStorage.getItem(this.preferencesKey);
            const modes = this._parsedModes;
            const adminDefault = this.normalizeViewMode(this.defaultViewMode);
            const resolveMode = (candidate) => {
                const normalized = this.normalizeViewMode(candidate);
                return modes.includes(normalized) ? normalized : modes[0];
            };
            if (prefs) {
                const parsed = JSON.parse(prefs);
                // Compare raw strings (not normalized) so 'richtext' (JS default, never
                // explicitly set) and 'Rich Text' (admin-selected in App Builder) are
                // treated as different — triggering a reset to the new admin default.
                const savedAdminDefault = parsed.defaultViewMode || 'richtext';
                if (savedAdminDefault !== this.defaultViewMode) {
                    this.viewMode = resolveMode(this.defaultViewMode);
                } else {
                    this.viewMode = resolveMode(parsed.viewMode || this.defaultViewMode);
                }
                this.editHeight = parsed.editHeight || 300;
            } else {
                this.viewMode = resolveMode(this.defaultViewMode);
            }
        } catch (error) {
            console.error('Error loading preferences:', error);
        }
    }

    savePreferences() {
        try {
            const prefs = { viewMode: this.viewMode, editHeight: this.editHeight, defaultViewMode: this.defaultViewMode };
            localStorage.setItem(this.preferencesKey, JSON.stringify(prefs));
        } catch (error) {
            console.error('Error saving preferences:', error);
        }
    }

    checkForBackup() {
        try {
            const backup = localStorage.getItem(this.backupKey);
            if (backup) {
                this.backupValue = backup;
                this.hasBackup = true;
            }
        } catch (error) {
            console.error('Error checking backup:', error);
        }
    }

    saveBackup() {
        try {
            if (this.draftValue !== this.fieldValue) {
                localStorage.setItem(this.backupKey, this.draftValue);
                this.backupValue = this.draftValue;
                this.hasBackup = true;
            } else {
                this.clearBackup();
            }
        } catch (error) {
            console.error('Error saving backup:', error);
        }
    }

    clearBackup() {
        try {
            localStorage.removeItem(this.backupKey);
            this.hasBackup = false;
            this.backupValue = '';
        } catch (error) {
            console.error('Error clearing backup:', error);
        }
    }

    loadSaveError() {
        try {
            const msg = localStorage.getItem(this.saveErrorKey);
            if (msg) this.saveError = msg;
        } catch (error) {
            console.error('Error loading saved error:', error);
        }
    }

    persistSaveError(msg) {
        try {
            localStorage.setItem(this.saveErrorKey, msg);
        } catch (error) {
            console.error('Error persisting save error:', error);
        }
    }

    clearPersistedSaveError() {
        try {
            localStorage.removeItem(this.saveErrorKey);
        } catch (error) {
            console.error('Error clearing save error:', error);
        }
    }

    // ---------- Toasts ----------
    showSuccess(message) {
        this.dispatchEvent(new ShowToastEvent({
            title: 'Success', message, variant: 'success'
        }));
    }

    showWarning(message) {
        this.dispatchEvent(new ShowToastEvent({
            title: 'Saved with changes', message, variant: 'warning', mode: 'sticky'
        }));
    }

    showError(message) {
        this.dispatchEvent(new ShowToastEvent({
            title: 'Error', message, variant: 'error', mode: 'sticky'
        }));
    }

    disconnectedCallback() {
        if (this.boundHandleResize) {
            document.removeEventListener('mousemove', this.boundHandleResize);
            document.removeEventListener('touchmove', this.boundHandleResize);
        }
        if (this.boundHandleResizeEnd) {
            document.removeEventListener('mouseup', this.boundHandleResizeEnd);
            document.removeEventListener('touchend', this.boundHandleResizeEnd);
        }
        document.body.classList.remove('richtext-resizing');
        if (this.isFullscreen) {
            document.body.classList.remove('rtr-fullscreen-open');
        }
    }
}
