import csv

def load_data(filename):
    with open(filename, 'r') as file:
        data = list(csv.reader(file))

    header = data[0]
    samples = data[1:]

    return header, samples


def find_s_algorithm(samples):
    # Initialize hypothesis to the first positive example
    hypothesis = None

    for sample in samples:
        if sample[-1].lower() == 'yes':
            hypothesis = sample[:-1]
            break

    # Compare with other positive examples
    for sample in samples:
        if sample[-1].lower() == 'yes':
            for i in range(len(hypothesis)):
                if hypothesis[i] != sample[i]:
                    hypothesis[i] = '?'

    return hypothesis


if __name__ == "__main__":
    filename = 'training_data.csv'

    header, samples = load_data(filename)

    final_hypothesis = find_s_algorithm(samples)

    print("Final hypothesis (most specific):")

    print([
        "{}: {}".format(attr, val)
        for attr, val in zip(header[:-1], final_hypothesis)
    ])