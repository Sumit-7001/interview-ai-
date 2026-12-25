import React, { useState } from 'react';
import {
  FileText,
  FileCode,
  X,
  Copy,
  ExternalLink,
  AlertCircle
} from 'lucide-react';
import {
  Attachment,
  AttachmentGroup,
  AttachmentMedia,
  AttachmentContent,
  AttachmentTitle,
  AttachmentDescription,
  AttachmentActions,
  AttachmentAction,
  AttachmentTrigger,
} from '@/components/ui/attachment';
import { Spinner } from '@/components/ui/spinner';
import Sidebar from './Sidebar';

export default function AttachmentDemo() {
  const [items, setItems] = useState([
    {
      id: 1,
      name: 'candidate-resume.pdf',
      meta: 'PDF · 1.4 MB',
      type: 'pdf',
      state: 'done',
    },
    {
      id: 2,
      name: 'workspace-photo.jpg',
      meta: 'JPG · 820 KB',
      type: 'image',
      src: 'https://images.unsplash.com/photo-1497366754035-f200968a6e72?w=500&auto=format&fit=crop&q=80',
      state: 'done',
    },
    {
      id: 3,
      name: 'technical-assessment.docx',
      meta: 'Uploading... (65%)',
      type: 'doc',
      state: 'uploading',
    },
    {
      id: 4,
      name: 'corrupted-document.zip',
      meta: 'Upload failed: Unsupported type',
      type: 'zip',
      state: 'error',
    },
  ]);

  const removeItem = (id) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  };

  return (
    <div className="min-h-screen flex bg-cream">
      <Sidebar />
      <main className="flex-1 p-8 md:p-12 overflow-y-auto max-w-7xl space-y-8">
        <div>
          <h2 className="text-3xl font-extrabold font-display text-midnight">
            Shadcn Base Attachment UI Components
          </h2>
          <p className="text-sm text-gray-500 mt-1">
            Displays files, images, upload progress, states, and action triggers.
          </p>
        </div>

      {/* 1. Horizontal Single Attachment */}
      <section className="bg-white rounded-2xl p-6 border border-cream-border shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider">
          1. Single Horizontal Attachment (Done State)
        </h3>
        <Attachment state="done" className="w-full max-w-md">
          <AttachmentMedia>
            <FileText className="text-primary" />
          </AttachmentMedia>
          <AttachmentContent>
            <AttachmentTitle>fullstack-engineer-cv.pdf</AttachmentTitle>
            <AttachmentDescription>PDF · 2.1 MB · ATS Verified</AttachmentDescription>
          </AttachmentContent>
          <AttachmentActions>
            <AttachmentAction aria-label="Copy link">
              <Copy />
            </AttachmentAction>
            <AttachmentAction aria-label="Remove file">
              <X />
            </AttachmentAction>
          </AttachmentActions>
        </Attachment>
      </section>

      {/* 2. Uploading & Processing State */}
      <section className="bg-white rounded-2xl p-6 border border-cream-border shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider">
          2. Uploading & Processing States (with Shimmer Animation)
        </h3>
        <div className="flex flex-wrap gap-4">
          <Attachment state="uploading" className="w-full max-w-md">
            <AttachmentMedia>
              <Spinner />
            </AttachmentMedia>
            <AttachmentContent>
              <AttachmentTitle>project-architecture.pdf</AttachmentTitle>
              <AttachmentDescription>Uploading to secure cloud storage...</AttachmentDescription>
            </AttachmentContent>
            <AttachmentActions>
              <AttachmentAction aria-label="Cancel upload">
                <X />
              </AttachmentAction>
            </AttachmentActions>
          </Attachment>

          <Attachment state="error" className="w-full max-w-md">
            <AttachmentMedia>
              <AlertCircle className="text-destructive" />
            </AttachmentMedia>
            <AttachmentContent>
              <AttachmentTitle>invalid-data-file.exe</AttachmentTitle>
              <AttachmentDescription>Rejected: Security policy blocked executable file</AttachmentDescription>
            </AttachmentContent>
            <AttachmentActions>
              <AttachmentAction aria-label="Dismiss error">
                <X />
              </AttachmentAction>
            </AttachmentActions>
          </Attachment>
        </div>
      </section>

      {/* 3. Vertical Card Orientation */}
      <section className="bg-white rounded-2xl p-6 border border-cream-border shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider">
          3. Vertical Orientation with Media & Image Previews
        </h3>
        <div className="flex flex-wrap gap-4">
          <Attachment orientation="vertical" state="done">
            <AttachmentMedia variant="image">
              <img
                src="https://images.unsplash.com/photo-1497366754035-f200968a6e72?w=400&auto=format&fit=crop&q=80"
                alt="Workspace"
              />
            </AttachmentMedia>
            <AttachmentContent>
              <AttachmentTitle>workspace.png</AttachmentTitle>
              <AttachmentDescription>PNG · 820 KB</AttachmentDescription>
            </AttachmentContent>
            <AttachmentActions>
              <AttachmentAction aria-label="Remove">
                <X />
              </AttachmentAction>
            </AttachmentActions>
          </Attachment>

          <Attachment orientation="vertical" state="done">
            <AttachmentMedia>
              <FileCode className="text-accent-indigo" />
            </AttachmentMedia>
            <AttachmentContent>
              <AttachmentTitle>algorithm.py</AttachmentTitle>
              <AttachmentDescription>Python · 14 KB</AttachmentDescription>
            </AttachmentContent>
            <AttachmentActions>
              <AttachmentAction aria-label="Remove">
                <X />
              </AttachmentAction>
            </AttachmentActions>
          </Attachment>
        </div>
      </section>

      {/* 4. AttachmentGroup (Scrollable row with snap & fade) */}
      <section className="bg-white rounded-2xl p-6 border border-cream-border shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider">
          4. AttachmentGroup (Horizontal Edge-Faded Snap Queue)
        </h3>
        <AttachmentGroup className="w-full">
          {items.map((item) => (
            <Attachment key={item.id} state={item.state} className="w-72">
              <AttachmentMedia variant={item.src ? 'image' : 'icon'}>
                {item.state === 'uploading' ? (
                  <Spinner />
                ) : item.src ? (
                  <img src={item.src} alt={item.name} />
                ) : item.type === 'pdf' ? (
                  <FileText className="text-primary" />
                ) : item.state === 'error' ? (
                  <AlertCircle className="text-destructive" />
                ) : (
                  <FileCode className="text-accent-indigo" />
                )}
              </AttachmentMedia>
              <AttachmentContent>
                <AttachmentTitle>{item.name}</AttachmentTitle>
                <AttachmentDescription>{item.meta}</AttachmentDescription>
              </AttachmentContent>
              <AttachmentActions>
                <AttachmentAction
                  aria-label={`Remove ${item.name}`}
                  onClick={() => removeItem(item.id)}
                >
                  <X />
                </AttachmentAction>
              </AttachmentActions>
            </Attachment>
          ))}
        </AttachmentGroup>
      </section>

      {/* 5. Clickable Attachment with Trigger */}
      <section className="bg-white rounded-2xl p-6 border border-cream-border shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider">
          5. Attachment with Full-Card Trigger (Clickable)
        </h3>
        <Attachment state="done" className="w-full max-w-md">
          <AttachmentMedia>
            <ExternalLink className="text-primary" />
          </AttachmentMedia>
          <AttachmentContent>
            <AttachmentTitle>Open Full Document</AttachmentTitle>
            <AttachmentDescription>Click anywhere to preview</AttachmentDescription>
          </AttachmentContent>
          <AttachmentActions>
            <AttachmentAction aria-label="Delete">
              <X />
            </AttachmentAction>
          </AttachmentActions>
          <AttachmentTrigger
            onClick={() => alert('AttachmentTrigger clicked!')}
            aria-label="Open document"
          />
        </Attachment>
        </section>
      </main>
    </div>
  );
}
