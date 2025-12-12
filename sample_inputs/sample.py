# Example file for testing the code-review agent

def analyze_data(data, threshold, limit, flag=False):
    # TODO: rewrite this function
    results = []
    for item in data:
        if item > threshold:
            if flag:
                for i in range(item):
                    if i % 5 == 0:
                        results.append(i)
            else:
                for i in range(item):
                    if i % 3 == 0:
                        results.append(i)
        else:
            for i in range(limit):
                if i % 2 == 0:
                    results.append(i)
    return results


def helper_function(a, b, c, d, e, f, g):
    # No docstring, too many parameters
    if a > 10:
        return a + b + c + d + e + f + g
    return a
