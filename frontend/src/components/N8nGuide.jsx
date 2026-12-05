import React from 'react';
import { Workflow, ExternalLink, ShieldCheck } from 'lucide-react';
import styles from './Settings.module.css';
import own from './N8nGuide.module.css';
import { t } from '../i18n';

// Settings > n8n guide: a help page only. StarkLLM's browser can work in the user's own n8n on this PC through the
// local allow-list (Settings > Privacy & network, desktop/local-allow.js); StarkLLM does not build workflows in n8n for
// the user. Commands and addresses are the same in every language and are not translated.
export const N8N_ADDRESS = 'http://localhost:5678';
export const COMMANDS = {
  npx: 'npx n8n',
  npm: 'npm install -g n8n\nn8n start',
  docker: 'docker volume create n8n_data\ndocker run -it --rm --name n8n -p 127.0.0.1:5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n',
};
export const DOCS = {
  home: 'https://docs.n8n.io/',
  npm: 'https://docs.n8n.io/hosting/installation/npm/',
  docker: 'https://docs.n8n.io/hosting/installation/docker/',
  telegram: 'https://docs.n8n.io/integrations/builtin/app-nodes/n8n-nodes-base.telegram/',
  rss: 'https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.rssfeedread/',
  schedule: 'https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/',
  form: 'https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.formtrigger/',
  sheets: 'https://docs.n8n.io/integrations/builtin/app-nodes/n8n-nodes-base.googlesheets/',
  localFile: 'https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.localfiletrigger/',
  license: 'https://docs.n8n.io/sustainable-use-license/',
};

function Code({ text }) {
  return <pre className={own.code} dir="ltr"><code>{text}</code></pre>;
}

function Doc({ href, label }) {
  return (
    <a className={own.doc} href={href} target="_blank" rel="noreferrer">
      <ExternalLink size={13} /> {label}
    </a>
  );
}

export default function N8nGuide({ onOpenSection }) {
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <Workflow size={24} className={styles.panelIcon} />
        <h2>{t('n8n guide')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('n8n connects apps and services into automatic workflows: when something happens, n8n does the next steps for you. You can run it on your own PC, so your workflows and their data stay with you.')}
      </p>
      <p className={own.note}>
        <ShieldCheck size={16} />
        <span>{t("StarkLLM does not build workflows in n8n for you. This page explains the steps, and you build your workflows yourself. Once you allow it, StarkLLM's browser can open your own n8n.")}</span>
      </p>

      <h3 className={styles.panelSubheader}>{t('1. Install n8n on your PC')}</h3>
      <ol className={own.steps}>
        <li>{t('Install Node.js (an LTS version) from nodejs.org. The n8n documentation says which versions it supports.')}</li>
        <li>
          {t('Open a terminal (on Windows: PowerShell) and start n8n with this command. The first start downloads n8n and takes a few minutes:')}
          <Code text={COMMANDS.npx} />
          {t('To keep n8n installed, use these two commands instead:')}
          <Code text={COMMANDS.npm} />
        </li>
        <li>
          {t('With Docker, these commands keep n8n reachable only from this PC (127.0.0.1) and its data in a volume:')}
          <Code text={COMMANDS.docker} />
        </li>
        <li>{t('When the terminal says the editor is ready, open {address} in your web browser and set up the owner account of your n8n. This account exists only in your own n8n.', { address: N8N_ADDRESS })}</li>
      </ol>
      <div className={own.docs}>
        <Doc href={DOCS.npm} label={t('Installing with npm')} />
        <Doc href={DOCS.docker} label={t('Installing with Docker')} />
      </div>

      <h3 className={styles.panelSubheader}>{t('2. Allow n8n in StarkLLM')}</h3>
      <ol className={own.steps}>
        <li>
          {t('Open Settings > Privacy & network.')}{' '}
          {onOpenSection && (
            <button type="button" className={own.link} onClick={() => onOpenSection('privacy')}>{t('Open Privacy & network')}</button>
          )}
        </li>
        <li>{t('Under "Local tools on this PC", type exactly the address you open n8n with, for example {address}, and click Add.', { address: N8N_ADDRESS })}</li>
        <li>{t('In a web task, name this address, for example: "Open {address} and show me my workflows." StarkLLM\'s browser then works only there, and it asks before it runs, activates, deletes or sends something.', { address: N8N_ADDRESS })}</li>
      </ol>

      <h3 className={styles.panelSubheader}>{t('3. Three ideas to try')}</h3>
      <p className={styles.hint}>
        {t('Each idea is a workflow you build yourself in the n8n editor: click + to add a step (a "node"), search for its name and fill in its fields. Test it with "Execute workflow"; when it works, switch the workflow to Active.')}
      </p>

      <section className={own.idea}>
        <h4>{t('Daily news to Telegram')}</h4>
        <ol className={own.steps}>
          <li>{t('In Telegram, write to @BotFather, send /newbot and answer its questions. Keep the token it gives you secret.')}</li>
          <li>{t('Add a "Schedule Trigger" node and set it to every day, for example at 7:00.')}</li>
          <li>{t('Add an "RSS Read" node and paste the RSS address of a news site you like.')}</li>
          <li>{t('Add a "Limit" node so that only the first 5 news items are sent.')}</li>
          <li>{t('Add a "Telegram" node with the action "Send a text message". Create a Telegram credential with your bot token, enter your chat ID, and drag the title and link of the news item into the text.')}</li>
        </ol>
        <p className={styles.hint}>{t('Send your bot a message first: a bot can only write to chats that wrote to it. The n8n documentation of the Telegram node explains how to find your chat ID. This workflow uses the internet: n8n fetches the news and Telegram delivers the messages.')}</p>
        <div className={own.docs}>
          <Doc href={DOCS.schedule} label={t('Schedule Trigger node')} />
          <Doc href={DOCS.rss} label={t('RSS Read node')} />
          <Doc href={DOCS.telegram} label={t('Telegram node')} />
        </div>
      </section>

      <section className={own.idea}>
        <h4>{t('Form to spreadsheet')}</h4>
        <ol className={own.steps}>
          <li>{t('Add an "n8n Form Trigger" node ("On form submission"). Give the form a title and fields, for example Name, Email and Message.')}</li>
          <li>{t('Add a "Google Sheets" node with the action "Append row in sheet". Connect your Google account, choose the spreadsheet and the sheet, and match each column to a form field.')}</li>
          <li>{t('Open the test address of the form, send it once, and check that a new row appears.')}</li>
          <li>{t('When the workflow is active, share the production address of the form: every answer becomes a row.')}</li>
        </ol>
        <p className={styles.hint}>{t('Google Sheets keeps the answers at Google. To keep them on your PC, store them with a node that saves locally instead; the n8n documentation lists the options of your version.')}</p>
        <div className={own.docs}>
          <Doc href={DOCS.form} label={t('n8n Form Trigger node')} />
          <Doc href={DOCS.sheets} label={t('Google Sheets node')} />
        </div>
      </section>

      <section className={own.idea}>
        <h4>{t('Watch a folder')}</h4>
        <ol className={own.steps}>
          <li>{t('Add a "Local File Trigger" node, choose "Changes involving a specific folder", enter the folder (for example the folder your scanner saves to) and watch for "File added".')}</li>
          <li>{t('Add the next step, for example a "Telegram" or "Send Email" node with the text "New file:" and the file path from the trigger.')}</li>
          <li>{t('Put a file into the folder to test it, then switch the workflow to Active.')}</li>
        </ol>
        <p className={styles.hint}>{t('If you cannot find the Local File Trigger node, your n8n has it switched off; the n8n documentation explains how to allow it. With Docker, the folder must also be mounted into the container.')}</p>
        <div className={own.docs}>
          <Doc href={DOCS.localFile} label={t('Local File Trigger node')} />
        </div>
      </section>

      <h3 className={styles.panelSubheader}>{t('Official n8n documentation')}</h3>
      <div className={own.docs}>
        <Doc href={DOCS.home} label={t('n8n documentation')} />
        <Doc href={DOCS.license} label={t('n8n licence (Sustainable Use License)')} />
      </div>
      <p className={styles.hint}>{t('These links open in your web browser.')}</p>
    </div>
  );
}
