import hashlib

def hash(msg: str) -> str:
    return hashlib.sha256(msg.encode()).hexdigest()

def bin2dec(bin_str: str, bit: int) -> str:
    padding_needed = (bit - len(bin_str) % bit) % bit
    bin_str = bin_str + '0' * padding_needed

    result = ''
    for i in range(0, len(bin_str), bit):
        chunk = bin_str[i:i+bit]
        decimal = int(chunk, 2)
        result += str(decimal)
    return result

def bin2hex(bin_str: str, bit: int = 4) -> str:
    padding_needed = (bit - len(bin_str) % bit) % bit
    bin_str = bin_str + '0' * padding_needed

    result = ''
    for i in range(0, len(bin_str), bit):
        chunk = bin_str[i:i+bit]
        num = int(chunk, 2)
        hex_num = format(num, 'x')
        result += str(hex_num)
    return result

def dec2bin(dec: int, bit: int, is_padded: bool = True) -> str:
    result = bin(dec).replace("0b", "")
    if is_padded:
        if len(result) % bit != 0:
            padding_length = bit - (len(result) % bit)
            result = '0' * padding_length + result
    return result
    
def hex2bin(hex_str: str, bit: int, is_padded: bool = True) -> str:
    result = ''
    for i in hex_str: 
        bin_str = bin(int(i, 16)).replace("0b", "")
        if is_padded and len(bin_str) % bit != 0: 
            padding_length = bit - (len(bin_str) % bit)
            bin_str = '0' * padding_length + bin_str
        result += bin_str
    return result
