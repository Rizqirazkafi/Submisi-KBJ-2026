from collections import defaultdict
import heapq

# Huffman Tree Node class
class Node:
    def __init__(self, char, freq):
        self.char = char
        self.freq = freq
        self.left = None
        self.right = None
    
    # Compare nodes based on frequency (for heap queue)
    def __lt__(self, other):
        return self.freq < other.freq

# Build Huffman Tree
def build_huffman_tree(frequency):
    heap = [Node(char, freq) for char, freq in frequency.items()]
    heapq.heapify(heap)
    
    while len(heap) > 1:
        left = heapq.heappop(heap)
        right = heapq.heappop(heap)
        merged = Node(None, left.freq + right.freq)
        merged.left = left
        merged.right = right
        heapq.heappush(heap, merged)
    
    return heap[0]

# Generate Huffman Codes from the tree
def generate_codes(node, current_code="", codes={}):
    if node is None:
        return
    
    if node.char is not None:
        codes[node.char] = current_code

    generate_codes(node.left, current_code + "0", codes)
    generate_codes(node.right, current_code + "1", codes)

# Compress the data using Huffman Coding
def huffman_compress(data):
    # Step 1: Calculate frequency of each symbol
    frequency = defaultdict(int)
    for char in data:
        frequency[char] += 1
    
    # Step 2: Build Huffman Tree
    root = build_huffman_tree(frequency)
    
    # Step 3: Generate Huffman Codes
    codes = {}
    generate_codes(root, "", codes)
    
    # Step 4: Encode the data using the generated codes
    encoded_data = ''.join([codes[char] for char in data])
    
    return encoded_data, codes