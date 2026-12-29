// The start page of a chat (ChatArea.jsx): what StarkLLM is for. The first card opens the file picker, the others ask
// about the documents of this workspace.
import { BookOpen, CalendarClock, FileText, Upload } from 'lucide-react';
import { t } from '../i18n';

// a function, not a list made once: t() is read when the page is drawn, so a change of language shows at once
export const starterPrompts = () => [
  {
    icon: Upload,
    title: t('Add a letter or document'),
    desc: t('A photo, a scan or a file: StarkLLM reads it on this computer'),
    upload: true
  },
  {
    icon: FileText,
    title: t('What does this letter want from me?'),
    desc: t('Sender, request and deadline, in simple words'),
    prompt: t('Explain my newest document in simple words: who sent it, what it wants from me, and by when. Name the page you read it on.'),
    // with the newest file's name, so the model does not have to guess which document is meant
    promptFor: (name) => t('Explain the document "{name}" in simple words: who sent it, what it wants from me, and by when.', { name })
  },
  {
    icon: CalendarClock,
    title: t('My deadlines and payments'),
    desc: t('Every date and amount in my documents'),
    prompt: t('List every deadline, due date and payment in my documents, sorted by date, with the amount and the document it comes from.')
  },
  {
    icon: BookOpen,
    title: t('Overview of my documents'),
    desc: t('What each document is about, by sender'),
    prompt: t('Give me a short overview of my documents: what each one is about, grouped by sender.')
  }
];
