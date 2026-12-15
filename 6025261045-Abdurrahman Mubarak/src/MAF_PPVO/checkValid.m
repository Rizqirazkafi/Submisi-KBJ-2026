function [flag,childout] = checkValid(childin,locCode)
flag = 1;
childout = cell(1,9);
for i = 1:16
    temp = childin(i);
    [row,col] = find(locCode == i);
    switch temp
        case 0
        case 1
            row = row - 1;
        case 2
            col = col -1;
        case 3
            row = row - 1;
            col = col - 1;
    end
    
    if row < 1 || col < 1
        flag = 0;
        break
    end
    
    startBin = locCode(row,col);  %A entering from path B
    childout{1,startBin} = [childout{1,startBin} i];
end

%Check if there is a many-to-one mapping, and rule out mappings that are just 
% self-maps
status = zeros(1,16);

for i = 1:9
    
    for j = 1:length(childout{i})
    index = childout{i}(j);
    status(index) = status(index)+1;
    end
end
for index=1:16
    if status(index) < 1
        flag = 0;
        break;
    end
    if status(index) >= 2
        flag = 0;
        break;
    end
end
% %Each peak point needs to have data embedded.
for i = 1:4

    if length(childout{i})<2
        flag = 0;
        break;
    end


end


end