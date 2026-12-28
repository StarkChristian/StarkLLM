// The offers under the newest answer: keep a rule for all chats (KeepRuleOffer) and stop the tip about a better model
// for the language of the message (RouteTipOff).
import React from 'react';
import KeepRuleOffer from './KeepRuleOffer';
import RouteTipOff from './RouteTipOff';

export default function AnswerOffers({ token, question, answer }) {
  return (
    <>
      <KeepRuleOffer token={token} question={question} />
      <RouteTipOff token={token} answer={answer} />
    </>
  );
}
