#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

// Baseline: O(n^2) brute-force maximum subarray sum
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) return 0;
    std::vector<long long> a(n);
    for (int i = 0; i < n; ++i) std::cin >> a[i];

    long long best = std::numeric_limits<long long>::min();
    for (int i = 0; i < n; ++i) {
        long long sum = 0;
        for (int j = i; j < n; ++j) {
            sum += a[j];
            best = std::max(best, sum);
        }
    }
    std::cout << best << "\n";
    return 0;
}
