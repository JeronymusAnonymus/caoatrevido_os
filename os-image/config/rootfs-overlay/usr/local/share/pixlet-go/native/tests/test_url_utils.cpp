// Plain-C++ tests for url_utils.h (no Qt, no Python):
//   g++ -std=c++17 -I native/src native/tests/test_url_utils.cpp -o /tmp/t && /tmp/t
#include "url_utils.h"

#include <cassert>
#include <iostream>

int main() {
    using namespace pixlet;
    const std::string search = "https://duckduckgo.com/?q=%s";

    assert(normalizeAddress("", search) == "pixgo://home");
    assert(normalizeAddress("  example.com ", search) ==
           "https://example.com");
    assert(normalizeAddress("www.google.com/search?q=x", search) ==
           "https://www.google.com/search?q=x");
    assert(normalizeAddress("https://pixlet.netlify.app", search) ==
           "https://pixlet.netlify.app");
    assert(normalizeAddress("localhost:8080/app", search) ==
           "http://localhost:8080/app");
    assert(normalizeAddress("pixgo://login", search) ==
           "https://pixlet.netlify.app/login");
    assert(normalizeAddress("pixgo://search-motor", search) ==
           "https://pixlet.netlify.app/search-motor");
    // Free text becomes a search, spaces encoded.
    assert(normalizeAddress("c a os", search) ==
           "https://duckduckgo.com/?q=c%20a%20os");
    assert(normalizeAddress("minecraft", search) ==
           "https://duckduckgo.com/?q=minecraft");
    // A dot in a sentence is not a host.
    assert(!looksLikeHost("ola. tudo bem"));
    assert(looksLikeHost("github.com/MCAI14/Pixlet-Go"));

    std::cout << "url_utils: all tests passed\n";
    return 0;
}
