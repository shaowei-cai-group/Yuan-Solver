// Independent numerical check of the Energy94 archive, not a general MPS reader.
// c++ -O2 -std=c++17 check_certificates.cpp -o /tmp/check-energy
// /tmp/check-energy energy94-dataset-logs-proofs [E001]
//
// This program reads only dataset/ and proofs/solve/. It checks the numerical
// certificates independently of solver logs and the archived audit.
// Only the supplied free-MPS layout is accepted (LF, integral data, no
// objective offset, minimization, and one explicit UP or BV per column).
// Each dense vector is headerless little-endian IEEE 754 binary64 in numeric
// x1..xn or c1..cm order. The LP and MIP witnesses must coincide in this set.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

using std::string;
using std::vector;

constexpr double feasibility_tol = 1e-7;  // absolute, including integer and dual sign residuals
constexpr double gap_tol = 1e-9;          // |objective - bound| / max(1, |objective|)

void require(bool ok, const string& message) {
    if (!ok) throw std::runtime_error(message);
}

string read_file(const string& path, size_t limit) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    require(in.is_open(), "cannot open " + path);
    const std::streamoff bytes = in.tellg();
    require(bytes > 0 && static_cast<size_t>(bytes) <= limit, "invalid size of " + path);
    string data(static_cast<size_t>(bytes), '\0');
    in.seekg(0);
    require(bool(in.read(data.data(), bytes)), "cannot read " + path);
    return data;
}

vector<double> witness(const string& prefix, const string& ext) {
    static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559);
    constexpr size_t limit = 8 * 1000000;
    const auto raw = read_file(prefix + ".mip." + ext, limit);
    require(raw.size() % 8 == 0, "incomplete binary64 value in " + ext);
    require(raw == read_file(prefix + ".lp." + ext, limit), "MIP and LP differ in " + ext);
    vector<double> v(raw.size() / 8 + 1);  // one-based to match MPS labels
    for (size_t j = 1; j < v.size(); ++j) {
        std::uint64_t bits = 0;
        for (int k = 7; k >= 0; --k)
            bits = (bits << 8) | static_cast<unsigned char>(raw[(j - 1) * 8 + k]);
        std::memcpy(&v[j], &bits, 8);
        // The cap also keeps intermediate products safely below overflow.
        require(std::isfinite(v[j]) && std::abs(v[j]) <= 1e20, "invalid value in " + ext);
    }
    return v;
}

// Match the archive syntax exactly. Reject unknown sections and extra data.
struct Reader {
    string text;
    size_t pos = 0;

    char peek() const { return text[pos]; }
    void expect(std::string_view s) {
        if (text.compare(pos, s.size(), s) != 0)
            throw std::runtime_error("unexpected MPS input at byte " + std::to_string(pos));
        pos += s.size();
    }
    int number() {
        const bool negative = peek() == '-';
        if (negative) ++pos;
        if (peek() < '0' || peek() > '9') throw std::runtime_error("missing MPS integer");
        int n = 0;
        while (peek() >= '0' && peek() <= '9') {
            if (n >= 100000000) throw std::runtime_error("oversized MPS integer");
            n = n * 10 + (text[pos++] - '0');
        }
        return negative ? -n : n;
    }
    int index(int count) {
        const int n = number();
        if (n <= 0 || n > count) throw std::runtime_error("MPS index out of range");
        return n;
    }
};

// Compensated summation reduces platform dependence for long rows.
struct Sum {
    double total = 0, correction = 0;
    void add(double x) {
        const double t = total + x;
        correction += std::abs(total) >= std::abs(x) ? (total - t) + x : (x - t) + total;
        total = t;
    }
    double value() const { return total + correction; }
};

void check(const string& root, const string& id) {
    const auto prefix = root + "/proofs/solve/" + id;
    const auto x = witness(prefix, "sol");
    auto y = witness(prefix, "dual");
    const int n = static_cast<int>(x.size()) - 1, m = static_cast<int>(y.size()) - 1;
    constexpr size_t limit = 128 * 1024 * 1024;
    Reader mip{read_file(root + "/dataset/mip/" + id + ".mps", limit)};
    Reader lp{read_file(root + "/dataset/lp/" + id + ".mps", limit)};
    vector<char> sense(m + 1);
    vector<Sum> residual(m + 1), reduced(n + 1);
    Sum objective, bound;
    double sign_error = 0, row_error = 0, box_error = 0, int_error = 0;

    mip.expect("NAME          MARKET\nROWS\n N  obj\n");
    for (int i = 1; i <= m; ++i) {
        mip.expect(" ");
        sense[i] = mip.peek();
        require(sense[i] == 'E' || sense[i] == 'L' || sense[i] == 'G', "bad row sense");
        ++mip.pos;
        mip.expect("  c");
        require(mip.number() == i, "unexpected row index");
        mip.expect("\n");
        // Project a small sign error to zero before using y as a multiplier.
        if ((sense[i] == 'L' && y[i] > 0) || (sense[i] == 'G' && y[i] < 0)) {
            sign_error = std::max(sign_error, std::abs(y[i]));
            y[i] = 0;
        }
    }

    mip.expect("COLUMNS\n");
    vector<int> seen(m + 1);
    int column = 0;
    while (mip.peek() == ' ') {
        mip.expect("    x");
        int j = mip.index(n);
        if (j != column && j != column + 1) throw std::runtime_error("unordered columns");
        column = j;
        mip.expect(" ");
        int i = 0;
        if (mip.peek() == 'o') mip.expect("obj ");
        else {
            mip.expect("c");
            i = mip.index(m);
            mip.expect(" ");
        }
        if (seen[i] == j) throw std::runtime_error("duplicate MPS coefficient");
        seen[i] = j;
        const double a = mip.number();
        mip.expect("\n");
        if (i == 0) {
            objective.add(a * x[j]);
            reduced[j].add(a);
        } else {
            residual[i].add(a * x[j]);
            reduced[j].add(-a * y[i]);
        }
    }
    require(column == n, "column count differs from witness length");
    mip.expect("RHS\n");
    int previous = 0;
    while (mip.peek() == ' ') {
        mip.expect("    rhs c");
        int i = mip.index(m);
        require(i > previous, "unordered or duplicate RHS");
        previous = i;
        mip.expect(" ");
        const double b = mip.number();
        mip.expect("\n");
        residual[i].add(-b);
        bound.add(b * y[i]);
    }
    for (int i = 1; i <= m; ++i) {
        const double r = residual[i].value();
        if (sense[i] != 'G') row_error = std::max(row_error, r);
        if (sense[i] != 'L') row_error = std::max(row_error, -r);
    }

    mip.expect("BOUNDS\n");
    require(mip.text.compare(0, mip.pos, lp.text, 0, mip.pos) == 0, "LP matrix or RHS differs");
    lp.pos = mip.pos;
    int binaries = 0;
    for (int j = 1; j <= n; ++j) {
        mip.expect(" ");
        const bool binary = mip.peek() == 'B';
        mip.expect(binary ? "BV bnd x" : "UP bnd x");
        require(mip.number() == j, "unexpected bound index");
        int up = 1;
        if (binary) {
            ++binaries;
            int_error = std::max(int_error, std::abs(x[j] - std::round(x[j])));
        } else {
            mip.expect(" ");
            up = mip.number();
            require(up >= 0, "negative upper bound");
        }
        mip.expect("\n");
        lp.expect(" UP bnd x");
        require(lp.number() == j, "unexpected LP bound index");
        lp.expect(" ");
        require(lp.number() == up, "LP upper bound differs");
        lp.expect("\n");
        box_error = std::max({box_error, -x[j], x[j] - up});
        // min over 0 <= x <= u of b'y + (c - A'y)'x bounds both LP and MIP.
        bound.add(std::min(0.0, up * reduced[j].value()));
    }
    require(binaries > 0, "missing binary variables");
    mip.expect("ENDATA\n");
    lp.expect("ENDATA\n");
    require(mip.pos == mip.text.size() && lp.pos == lp.text.size(), "trailing MPS data");
    const double z = objective.value(), lower = bound.value();
    const double gap = std::abs(z - lower) / std::max(1.0, std::abs(z));
    std::cout << id << ',' << z << ',' << lower << ',' << row_error << ',' << box_error
              << ',' << int_error << ',' << sign_error << ',' << gap << '\n';
    require(std::max({row_error, box_error, int_error, sign_error}) <= feasibility_tol,
            "feasibility tolerance exceeded");
    require(gap <= gap_tol, "relative gap tolerance exceeded");
}

int main(int argc, char** argv) {
    if (argc < 2 || argc > 3) {
        std::cerr << "Usage: check-energy ARCHIVE_DIRECTORY [E001..E094]\n";
        return 2;
    }
    int checked = 0;
    std::cout << std::setprecision(17)
              << "id,objective,lp_bound,row_error,box_error,int_error,sign_error,relative_gap\n";
    for (int i = 1; i <= 94; ++i) {
        const string id = "E" + std::to_string(1000 + i).substr(1);
        if (argc == 3 && id != argv[2]) continue;
        try {
            check(argv[1], id);
            ++checked;
        } catch (const std::exception& error) {
            std::cerr << id << " failed: " << error.what() << '\n';
            return 1;
        }
    }
    if (!checked) {
        std::cerr << "Expected an ID from E001 through E094\n";
        return 2;
    }
    std::cerr << "Passed numerical checks for " << checked << " MIP/LP pair(s)\n";
    return 0;
}
