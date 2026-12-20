// Why a search service did not answer with the user's own key (engine: services/search_service.py, REASONS).
import { tIn } from '../i18n';
import { isolate } from './bidi';
import { searchServiceName } from './searchKey';

export function searchKeyProblem(lang, reason, id) {
  const service = { service: isolate(searchServiceName(id)) };
  switch (reason) {
    case 'key': return tIn(lang, '{service} does not accept your key. Check the key, and whether it is meant for web search.', service);
    case 'quota': return tIn(lang, 'Your key for {service} is used up: the service allows no more searches with it now.', service);
    case 'busy': return tIn(lang, 'Too many searches in a short time for {service}. Try again in a moment.', service);
    case 'unreachable': return tIn(lang, '{service} cannot be reached.', service);
    case 'offline': return tIn(lang, 'Nothing was sent: StarkLLM is in Offline or Confidential mode.');
    default: return tIn(lang, '{service} did not answer as expected. Try again later.', service);
  }
}
