# RAG History UI Integration Guide

This guide explains how to integrate the Document History and Mind Map History panels into your Studio UI.

## Components Created

### 1. DocumentHistoryPanel
**Location**: `apps/ui/app/components/studio/DocumentHistoryPanel.tsx`

**Features**:
- Shows all uploaded documents with status (processing/ready/error)
- Real-time status updates
- Document details (file size, chunks, characters)
- Delete documents
- Refresh list
- Timestamps for upload and processing

### 2. MindMapHistoryPanel
**Location**: `apps/ui/app/components/studio/MindMapHistoryPanel.tsx`

**Features**:
- Shows all generated mind map versions
- View any historical version
- Download mind map as JSON
- Delete old snapshots
- Stats (nodes, edges, source documents)
- Trigger type badges (upload, query, manual, scheduled)

### 3. useRAGHistory Hook
**Location**: `apps/ui/app/lib/hooks/use-rag-history.ts`

**Features**:
- Manages panel visibility state
- Toggles between panels
- Auto-closes one when opening the other

## Integration Example

### Basic Usage

```typescript
import React from 'react';
import { useRAGHistory } from '@/lib/hooks/use-rag-history';
import DocumentHistoryPanel from '@/components/studio/DocumentHistoryPanel';
import MindMapHistoryPanel from '@/components/studio/MindMapHistoryPanel';
import { FileText, Network } from 'lucide-react';

export function StudioPage({ sessionId }: { sessionId?: string }) {
    const {
        showDocumentHistory,
        showMindMapHistory,
        toggleDocumentHistory,
        toggleMindMapHistory,
        closeDocumentHistory,
        closeMindMapHistory,
    } = useRAGHistory();

    const [selectedSnapshot, setSelectedSnapshot] = useState(null);

    const handleViewSnapshot = (snapshot) => {
        setSelectedSnapshot(snapshot);
        closeMindMapHistory();
        // Load snapshot into ArchitectureView
    };

    return (
        <div className="relative h-screen">
            {/* Header with History Buttons */}
            <header className="flex items-center justify-between p-4 border-b">
                <h1>Studio</h1>

                <div className="flex items-center gap-2">
                    {/* Document History Button */}
                    <button
                        onClick={toggleDocumentHistory}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors ${
                            showDocumentHistory
                                ? 'bg-blue-500 text-white'
                                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                        }`}
                    >
                        <FileText className="w-5 h-5" />
                        <span>Documents</span>
                    </button>

                    {/* Mind Map History Button */}
                    <button
                        onClick={toggleMindMapHistory}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors ${
                            showMindMapHistory
                                ? 'bg-purple-500 text-white'
                                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                        }`}
                    >
                        <Network className="w-5 h-5" />
                        <span>Mind Maps</span>
                    </button>
                </div>
            </header>

            {/* Main Content */}
            <div className="flex-1 relative">
                {/* Your existing Studio content */}
                <div>Studio content here...</div>

                {/* History Panels (Slide In from sides) */}
                {showDocumentHistory && (
                    <DocumentHistoryPanel
                        sessionId={sessionId}
                        onClose={closeDocumentHistory}
                        onRefresh={() => {
                            // Refresh mind map if needed
                        }}
                    />
                )}

                {showMindMapHistory && (
                    <MindMapHistoryPanel
                        sessionId={sessionId}
                        onClose={closeMindMapHistory}
                        onViewSnapshot={handleViewSnapshot}
                    />
                )}
            </div>
        </div>
    );
}
```

### Integration with Upload Modal

Modify your existing Upload Modal to show document history after upload:

```typescript
import { useRAGHistory } from '@/lib/hooks/use-rag-history';

function UploadModal({ onClose, onUpload }) {
    const { toggleDocumentHistory } = useRAGHistory();

    const handleUploadComplete = (files: File[]) => {
        onUpload(files);
        onClose();
        // Show document history after upload
        setTimeout(() => {
            toggleDocumentHistory();
        }, 500);
    };

    return (
        <div>
            {/* Upload UI */}
        </div>
    );
}
```

### Integration with ArchitectureView

Allow viewing historical mind map snapshots:

```typescript
import ArchitectureView from '@/components/studio/ArchitectureView';

function StudioMindMap({ sessionId }) {
    const { showMindMapHistory, closeMindMapHistory } = useRAGHistory();
    const [graphData, setGraphData] = useState(null);
    const [snapshotTitle, setSnapshotTitle] = useState('Current Mind Map');

    const handleViewSnapshot = (snapshot) => {
        // Load historical snapshot
        setGraphData(snapshot.graph_data);
        setSnapshotTitle(snapshot.title);
        closeMindMapHistory();
    };

    return (
        <div>
            <div className="flex items-center justify-between mb-4">
                <h2>{snapshotTitle}</h2>
                <button onClick={() => setGraphData(null)}>
                    View Current
                </button>
            </div>

            <ArchitectureView
                graphData={graphData}
                sessionId={sessionId}
            />

            {showMindMapHistory && (
                <MindMapHistoryPanel
                    sessionId={sessionId}
                    onClose={closeMindMapHistory}
                    onViewSnapshot={handleViewSnapshot}
                />
            )}
        </div>
    );
}
```

## UI/UX Best Practices

### Panel Positioning

Both panels slide in from the sides:
- **DocumentHistoryPanel**: Left side (400px width)
- **MindMapHistoryPanel**: Right side (400px width)

They use `fixed` positioning with smooth animations:
```css
position: fixed;
inset-y-0;
/* Left: left-0, Right: right-0 */
z-index: 100;
animation: slide-in 300ms ease-out;
```

### Auto-Close Behavior

When one panel opens, the other closes automatically:
```typescript
const toggleDocumentHistory = () => {
    setShowDocumentHistory(!showDocumentHistory);
    if (!showDocumentHistory && showMindMapHistory) {
        setShowMindMapHistory(false);
    }
};
```

### Responsive Design

For mobile/tablet, consider:
- Making panels full-width on small screens
- Converting to bottom sheets instead of side panels
- Adding a dedicated "History" page

Example responsive adjustment:
```typescript
<div className={`
    fixed inset-y-0 left-0
    w-full sm:w-[400px]
    md:w-[400px] lg:w-[450px]
`}>
```

### Loading States

Both panels show appropriate loading states:
- Initial load: Spinner with "Loading..." message
- Empty state: Icon with "No documents/mind maps yet"
- Error state: Error icon with retry button

### Real-time Updates

Add polling or WebSocket updates:
```typescript
useEffect(() => {
    const interval = setInterval(() => {
        if (showDocumentHistory) {
            fetchDocuments();
        }
    }, 5000); // Poll every 5 seconds

    return () => clearInterval(interval);
}, [showDocumentHistory]);
```

## Styling Customization

### Color Schemes

**Document History** (Blue theme):
```css
.document-panel {
    --primary: #3B82F6; /* blue-500 */
    --primary-light: #EFF6FF; /* blue-50 */
    --primary-dark: #1D4ED8; /* blue-700 */
}
```

**Mind Map History** (Purple theme):
```css
.mindmap-panel {
    --primary: #A855F7; /* purple-500 */
    --primary-light: #FAF5FF; /* purple-50 */
    --primary-dark: #7E22CE; /* purple-700 */
}
```

### Animations

Entry animations:
```typescript
className="animate-in slide-in-from-left duration-300"  // Left panel
className="animate-in slide-in-from-right duration-300" // Right panel
```

### Icons

Both panels use `lucide-react` icons for consistency:
- FileText, CheckCircle, Clock, XCircle (Document statuses)
- Network, Layers, ArrowRight (Mind map elements)

## API Endpoints Used

### Document History
```typescript
GET /api/rag/documents?session_id={sessionId}
DELETE /api/rag/documents/{documentId}
```

### Mind Map History
```typescript
GET /api/rag/knowledge-graph/snapshots?session_id={sessionId}
GET /api/rag/knowledge-graph/snapshots/{snapshotId}
DELETE /api/rag/knowledge-graph/snapshots/{snapshotId}
```

### Entity Extraction History
```typescript
GET /api/rag/extractions?document_id={documentId}
GET /api/rag/extractions?session_id={sessionId}
```

## Complete Integration Checklist

- [ ] Import DocumentHistoryPanel component
- [ ] Import MindMapHistoryPanel component
- [ ] Use useRAGHistory hook
- [ ] Add "Documents" button to header
- [ ] Add "Mind Maps" button to header
- [ ] Handle onViewSnapshot for loading historical mind maps
- [ ] Handle onRefresh for updating current mind map
- [ ] Test panel toggle behavior
- [ ] Test document deletion
- [ ] Test snapshot deletion
- [ ] Test snapshot viewing
- [ ] Test download JSON functionality
- [ ] Add error handling
- [ ] Add loading states
- [ ] Test responsive behavior

## Future Enhancements

1. **Search & Filter**
   - Search documents by name
   - Filter by status (ready/processing/error)
   - Filter mind maps by trigger type

2. **Batch Operations**
   - Select multiple documents to delete
   - Compare multiple mind map versions

3. **Export Options**
   - Export all mind maps as ZIP
   - Export document list as CSV

4. **Comparison View**
   - Side-by-side mind map comparison
   - Diff visualization between versions

5. **Tags & Labels**
   - Tag documents and mind maps
   - Filter by tags

6. **Collaboration**
   - Share specific mind map versions
   - Comment on snapshots

## Troubleshooting

### Panels Don't Appear

1. Check if RAG service is running:
   ```bash
   curl http://localhost:8002/health
   ```

2. Check browser console for API errors

3. Verify session_id is being passed correctly

### Data Not Loading

1. Check if database migration was applied:
   ```bash
   docker exec intellibooks-postgres psql -U admin -d intellibooks -c "\dt" | grep knowledge
   ```

2. Verify repositories are initialized in RAG service logs

3. Check network tab for failed API requests

### Styles Look Wrong

1. Ensure Tailwind CSS is configured correctly
2. Check if lucide-react is installed
3. Verify all imports are correct

## Support

For issues or questions:
- Check the RAG History Tracking documentation
- Review API endpoint logs
- Check browser console for errors
- Verify database schema is up to date
