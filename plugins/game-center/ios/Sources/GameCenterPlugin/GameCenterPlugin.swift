import Foundation
import Capacitor
import GameKit

// Game Center köprüsü: oyuncuyu sessizce bağlar, skor gönderir, Apple'ın sıralama ekranını açar.
@objc(GameCenterPlugin)
public class GameCenterPlugin: CAPPlugin, CAPBridgedPlugin, GKGameCenterControllerDelegate {
    public let identifier = "GameCenterPlugin"
    public let jsName = "GameCenter"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "signIn", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "submitScore", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "showLeaderboard", returnType: CAPPluginReturnPromise)
    ]

    private var waiting: [CAPPluginCall] = []
    private var started = false
    private var finished = false
    private var lastError = ""

    private func info() -> [String: Any] {
        let p = GKLocalPlayer.local
        return ["authenticated": p.isAuthenticated, "name": p.isAuthenticated ? p.displayName : "", "error": lastError]
    }

    @objc func signIn(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            let p = GKLocalPlayer.local
            if p.isAuthenticated || self.finished { call.resolve(self.info()); return }
            self.waiting.append(call)
            if self.started { return }
            self.started = true
            p.authenticateHandler = { [weak self] vc, error in
                guard let self = self else { return }
                if let vc = vc {
                    self.bridge?.viewController?.present(vc, animated: true)
                    return
                }
                self.finished = true
                self.lastError = error?.localizedDescription ?? ""
                let calls = self.waiting
                self.waiting = []
                let r = self.info()
                calls.forEach { $0.resolve(r) }
                self.notifyListeners("gcChange", data: r)
            }
        }
    }

    @objc func submitScore(_ call: CAPPluginCall) {
        guard let id = call.getString("id"), let score = call.getInt("score") else {
            call.reject("id ve score gerekli"); return
        }
        guard GKLocalPlayer.local.isAuthenticated else { call.resolve(["sent": false]); return }
        GKLeaderboard.submitScore(score, context: 0, player: GKLocalPlayer.local, leaderboardIDs: [id]) { error in
            if let error = error { call.resolve(["sent": false, "error": error.localizedDescription]) }
            else { call.resolve(["sent": true]) }
        }
    }

    @objc func showLeaderboard(_ call: CAPPluginCall) {
        let id = call.getString("id")
        DispatchQueue.main.async {
            guard GKLocalPlayer.local.isAuthenticated else { call.resolve(["shown": false]); return }
            let vc: GKGameCenterViewController
            if let id = id, !id.isEmpty {
                vc = GKGameCenterViewController(leaderboardID: id, playerScope: .global, timeScope: .allTime)
            } else {
                vc = GKGameCenterViewController(state: .leaderboards)
            }
            vc.gameCenterDelegate = self
            self.bridge?.viewController?.present(vc, animated: true)
            call.resolve(["shown": true])
        }
    }

    public func gameCenterViewControllerDidFinish(_ gameCenterViewController: GKGameCenterViewController) {
        gameCenterViewController.dismiss(animated: true) {
            self.notifyListeners("gcClosed", data: [:])
        }
    }
}
