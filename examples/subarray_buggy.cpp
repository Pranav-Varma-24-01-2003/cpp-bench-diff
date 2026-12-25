#include <algorithm>
#include <iostream>
#include <vector>

// Intentionally buggy candidate: resets sum to 0, failing when all values are negative.
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) return 0;
    std::vector<long long> a(n);
    for (int i = 0; i < n; ++i) std::cin >> a[i];

    long long cur = 0;
    long long best = 0;
    for (int i = 0; i < n; ++i) {
        cur = std::max(0LL, cur + a[i]);
        best = std::max(best, cur);
    }
    std::cout << best << "\n";
    return 0;
}
