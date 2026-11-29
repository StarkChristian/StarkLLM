import Foundation
import Testing

/// The app runs on iPhone and iPad (UIDeviceFamily 1 and 2), and on iPad in every orientation (Split View needs that).
struct DeviceTests {
    @Test func iPhoneAndIPad() throws {
        let families = try #require(Bundle.main.object(forInfoDictionaryKey: "UIDeviceFamily") as? [Int])
        #expect(Set(families) == [1, 2])
    }

    @Test func everyOrientationOnIPad() throws {
        // the file itself: Bundle reads "~ipad" keys only on an iPad
        let url = try #require(Bundle.main.url(forResource: "Info", withExtension: "plist"))
        let plist = try #require(try PropertyListSerialization.propertyList(from: Data(contentsOf: url), format: nil) as? [String: Any])
        let orientations = try #require(plist["UISupportedInterfaceOrientations~ipad"] as? [String])
        #expect(Set(orientations) == ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationPortraitUpsideDown",
                                      "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"])
    }
}
