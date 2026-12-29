import UIKit
import WebKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ application: UIApplication, didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        let window = UIWindow(frame: UIScreen.main.bounds)
        window.rootViewController = AdminController()
        window.makeKeyAndVisible()
        self.window = window
        return true
    }
}
final class AdminController: UIViewController, WKNavigationDelegate {
    private let home = URL(string: "https://dining.jayalakshmi.in/")!
    private let web = WKWebView(frame: .zero, configuration: WKWebViewConfiguration())
    private let retry = UIButton(type: .system)
    private var retryTask: DispatchWorkItem?
    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        web.navigationDelegate = self
        web.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(web)
        retry.setTitle("Connection unavailable · Retry", for: .normal)
        retry.addTarget(self, action: #selector(load), for: .touchUpInside)
        retry.backgroundColor = .systemBackground
        retry.translatesAutoresizingMaskIntoConstraints = false
        retry.isHidden = true
        view.addSubview(retry)
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            web.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            web.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            retry.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            retry.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
        let refresh = UIRefreshControl()
        refresh.addTarget(self, action: #selector(load), for: .valueChanged)
        web.scrollView.refreshControl = refresh
        load()
    }
    @objc private func load() {
        retryTask?.cancel()
        web.load(URLRequest(url: home))
    }
    private func failed() {
        web.scrollView.refreshControl?.endRefreshing()
        retry.isHidden = false
        retryTask?.cancel()
        let task = DispatchWorkItem { [weak self] in self?.load() }
        retryTask = task
        DispatchQueue.main.asyncAfter(deadline: .now() + 5, execute: task)
    }
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, url.scheme == "https", url.host == home.host, url.port == nil || url.port == 443 else { decisionHandler(.cancel); return }
        guard action.targetFrame?.isMainFrame == true, url.path == "/" || url.path.isEmpty, url.query == nil else { decisionHandler(.cancel); return }
        decisionHandler(.allow)
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        retryTask?.cancel()
        retry.isHidden = true
        web.scrollView.refreshControl?.endRefreshing()
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { failed() }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { failed() }
}
