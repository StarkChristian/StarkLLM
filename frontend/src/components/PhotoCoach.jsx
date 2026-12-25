// "Check the photo" before a picture is uploaded and read (utils/photoCoach.js). usePhotoCoach gives ok(file, again):
// true when the picture looks fine or the user chose "Use anyway"; false when they chose "Choose another" (a file
// chooser for pictures opens, and the new picture goes to again(), which looks at it once more).
import React, { useRef, useState } from 'react';
import ConfirmDialog from './ConfirmDialog';
import { coachLabels, coachText, photoProblems } from '../utils/photoCoach';

const PICTURES = '.jpg,.jpeg,.png,.webp,.tif,.tiff';

export function usePhotoCoach(getHeaders) {
  const [asking, setAsking] = useState(null);
  const pickerRef = useRef(null);
  const againRef = useRef(null);

  const ok = async (file, again) => {
    const problems = await photoProblems(file, getHeaders());
    if (!problems.length) return true;
    return new Promise((resolve) => setAsking({ text: coachText(problems), resolve, again }));
  };

  const answer = (use) => {
    const { resolve, again } = asking || {};
    setAsking(null);
    if (!use && again && pickerRef.current) {
      againRef.current = again;
      pickerRef.current.value = '';
      pickerRef.current.click(); // still within the click on the button: the browser lets the chooser open
    }
    if (resolve) resolve(use);
  };

  const labels = coachLabels();
  const dialog = (
    <>
      <input
        ref={pickerRef}
        type="file"
        accept={PICTURES}
        hidden
        onChange={(e) => {
          const f = e.target.files && e.target.files[0];
          if (f && againRef.current) againRef.current(f);
        }}
      />
      {asking && (
        <ConfirmDialog
          title={labels.title}
          message={asking.text}
          confirmLabel={labels.use}
          cancelLabel={labels.other}
          danger={false}
          onConfirm={() => answer(true)}
          onCancel={() => answer(false)}
        />
      )}
    </>
  );
  return { ok, dialog };
}
