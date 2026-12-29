// Pixlet-Go native (C++/Qt6) — URL helpers without any Qt dependency,
// so they can be unit-tested with a plain C++ compiler.
#pragma once

#include <algorithm>
#include <cctype>
#include <string>

namespace pixlet {

inline std::string trim(const std::string &in) {
    size_t b = 0, e = in.size();
    while (b < e && std::isspace(static_cast<unsigned char>(in[b]))) ++b;
    while (e > b && std::isspace(static_cast<unsigned char>(in[e - 1]))) --e;
    return in.substr(b, e - b);
}

inline std::string lower(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(),
                   [](unsigned char c) { return std::tolower(c); });
    return s;
}

inline std::string urlEncode(const std::string &in) {
    static const char *hex = "0123456789ABCDEF";
    std::string out;
    for (unsigned char c : in) {
        if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
            out += static_cast<char>(c);
        } else {
            out += '%';
            out += hex[c >> 4];
            out += hex[c & 15];
        }
    }
    return out;
}

// pixgo:// shortcuts kept from the original Pixlet-Go.
inline std::string pixgoRoute(const std::string &input) {
    const std::string t = lower(trim(input));
    if (t == "pixgo://home" || t == "pixgo:home")
        return "https://pixlet.netlify.app";
    if (t == "pixgo://login" || t == "pixgo:login")
        return "https://pixlet.netlify.app/login";
    if (t == "pixgo://search-motor" || t == "pixgo:search-motor")
        return "https://pixlet.netlify.app/search-motor";
    if (t == "pixgo://developer" || t == "pixgo:developer")
        return "https://pixlet.netlify.app/developer";
    return "";
}

inline bool looksLikeHost(const std::string &t) {
    if (t.empty() || t.find(' ') != std::string::npos) return false;
    const std::string host = t.substr(0, t.find_first_of("/?#"));
    if (host == "localhost" || host.rfind("localhost:", 0) == 0) return true;
    const size_t dot = host.rfind('.');
    if (dot == std::string::npos || dot == 0 || dot + 1 >= host.size())
        return false;
    // TLD: at least two letters (before an optional :port).
    std::string tld = host.substr(dot + 1);
    tld = tld.substr(0, tld.find(':'));
    if (tld.size() < 2) return false;
    return std::all_of(tld.begin(), tld.end(),
                       [](unsigned char c) { return std::isalpha(c); });
}

// Turn what the user typed in the address bar into a URL to load.
// searchTemplate must contain "%s" (replaced by the encoded query).
inline std::string normalizeAddress(const std::string &input,
                                    const std::string &searchTemplate) {
    const std::string t = trim(input);
    if (t.empty()) return "pixgo://home";
    const std::string route = pixgoRoute(t);
    if (!route.empty()) return route;
    const std::string low = lower(t);
    if (low.rfind("https://", 0) == 0 || low.rfind("http://", 0) == 0 ||
        low.rfind("file://", 0) == 0 || low.rfind("about:", 0) == 0 ||
        low.rfind("data:", 0) == 0)
        return t;
    if (looksLikeHost(t)) {
        const bool local = lower(t).rfind("localhost", 0) == 0;
        return (local ? "http://" : "https://") + t;
    }
    std::string out = searchTemplate;
    const size_t pos = out.find("%s");
    if (pos != std::string::npos)
        out.replace(pos, 2, urlEncode(t));
    else
        out += urlEncode(t);
    return out;
}

} // namespace pixlet
