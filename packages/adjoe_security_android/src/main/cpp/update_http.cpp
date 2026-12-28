#include <algorithm>
#include <cctype>
#include <cstddef>
#include <string>

// Strict framing for a small HTTP/1 response; no chunking, redirects or compression.
bool adjoe_parse_update_http(const std::string& message, std::string& body) {
    body.clear();
    const auto separator = message.find("\r\n\r\n");
    if (separator == std::string::npos || separator > 16384) return false;
    const auto first_end = message.find("\r\n");
    if (first_end == std::string::npos || first_end > separator) return false;
    const auto status = message.substr(0, first_end);
    if (status != "HTTP/1.0 200 OK" && status != "HTTP/1.1 200 OK" &&
        status != "HTTP/1.0 200" && status != "HTTP/1.1 200") return false;
    bool has_length = false;
    size_t length = 0;
    size_t position = first_end + 2;
    while (position < separator) {
        const auto end = message.find("\r\n", position);
        if (end == std::string::npos || end > separator || end == position) return false;
        const auto colon = message.find(':', position);
        if (colon == std::string::npos || colon >= end || colon == position) return false;
        std::string name = message.substr(position, colon - position);
        for (char& c : name) {
            if (!std::isalnum(static_cast<unsigned char>(c)) && c != '-') return false;
            c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        }
        std::string value = message.substr(colon + 1, end - colon - 1);
        while (!value.empty() && (value.front() == ' ' || value.front() == '\t')) value.erase(value.begin());
        while (!value.empty() && (value.back() == ' ' || value.back() == '\t')) value.pop_back();
        for (unsigned char c : value) if (c < 32 && c != '\t') return false;
        if (name == "transfer-encoding" || name == "content-encoding") return false;
        if (name == "content-length") {
            if (has_length || value.empty() || value.size() > 6) return false;
            has_length = true;
            for (char c : value) {
                if (c < '0' || c > '9') return false;
                length = length * 10 + static_cast<size_t>(c - '0');
            }
        }
        position = end + 2;
    }
    if (!has_length || length == 0 || length > 180000 || message.size() - separator - 4 != length) return false;
    body.assign(message.data() + separator + 4, length);
    return true;
}
