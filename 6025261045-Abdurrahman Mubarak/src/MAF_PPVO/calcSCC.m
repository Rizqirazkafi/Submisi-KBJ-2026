function SCC = calcSCC(context)

% 输入:
% context : 排序后的参考像素(行向量或列向量)
%
% 输出:
% SCC : 排序一致性

context = double(context(:));      % 转成列向量
context = sort(context);      % 先排序

K = length(context);

if K < 2
    SCC = 0;
    return;
end

diffValue = abs(diff(context));

SCC = mean(diffValue);

end