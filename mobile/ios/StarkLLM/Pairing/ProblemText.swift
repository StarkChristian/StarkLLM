import Foundation
import StarkCore

extension Problem {
    /// what the screens say about a problem (the Android app's texts)
    var text: String {
        switch self {
        case .unreachable: String(localized: "error_unreachable_ios")
        case .unreachableAway: String(localized: "error_unreachable_away_ios")
        case .wrongPC: String(localized: "error_wrong_pc_ios")
        case .codeClosed: String(localized: "error_code_closed")
        case .wrongCode: String(localized: "error_wrong_code")
        case .pairingRefused: String(localized: "error_pair_refused_ios")
        case .pairingTimeout: String(localized: "error_pair_timeout")
        case .pairingBusy: String(localized: "error_pair_busy_ios")
        case .tooManyDevices: String(localized: "error_too_many_ios")
        case .unpaired: String(localized: "error_unpaired_ios")
        case .pcOffline: String(localized: "error_pc_offline_ios")
        case .pcLocked: String(localized: "error_pc_locked_ios")
        case .notSignedIn: String(localized: "several_accounts_ios")
        case .notAllowed: String(localized: "error_not_allowed_ios")
        case .awayOff: String(localized: "error_away_off_ios")
        case .pairAtHome: String(localized: "error_pair_at_home_ios")
        case .noAnswer, .notReady: String(localized: "error_no_answer")
        case .tooManyTries: String(localized: "error_too_many_tries")
        case .server: String(localized: "error_server")
        }
    }
}
