function [mapList,EC_List,Unit_CD_List,ED_List]= Construct_Map
mapList = zeros(1000,16);
locCode = [10 12 14 16;
    5  7  9 15;
    2  4  8 13;
    1  3  6 11];  
locCode = rot90(locCode,3);  

childin2 = zeros(1,16);
% 
i1 = 0;
index = 0;
for i2 = [0 2]
    for i3 = [0 1]
        for i4 = [0 1 2 3]
            for i5 = [0 2]
                for i6 = [0 1]
                    for i7 = [0 1 2 3]
                        for i8 = [0 1 2 3]
                            for i9 = [0 1 2 3]
                                for i10 = [2]
                                    for i11 = [1]
                                        for i12 = [2 3]
                                            for i13 = [1 3]
                                                for i14 = [2 3]
                                                    for i15 = [1 3]
                                                        for i16 = [3]
                                                           
                                
                                childin2(1,1:16) = [i1,i2,i3,i4,i5,i6,i7,i8,i9,i10,i11,i12,i13,i14,i15,i16];
                                                                
                                [flag,testout] = checkValid(childin2,locCode); %改动是否合理
                                if flag == 0
                                    continue
                                end
                                index = index + 1;
                                mapList(index,1:16) = childin2;
                                                        end
                                                    end
                                                end
                                            end
                                        end
                                    end
                                end
                                                        
                            end
                        end
                    end
                end
            end
        end
    end
end
mapList = mapList(1:index,:);
[EC_List,Unit_CD_List,ED_List,mapList]=Mapping_H(mapList,locCode);
end

function [EC_List,Unit_CD_List,ED_List,new_mapList]=Mapping_H(mapList,locCode)
[r,c]=size(mapList);
new_mapList=zeros(r,c);
R_2Dbin=zeros(r,1);
EC_List= cell(1,r);
ED_List= cell(1,r);
Unit_CD_List= cell(1,r);
nn=1;
for n=1:r
    childin=mapList(n,:);
    % if childin==[0 0 1 2 2 1 2 1 1 2 1 3 1 3 1 3]
    %     n
    % end
    T_EC=zeros(3,3);
    T_ED=zeros(3,3);
for i = 1:16
    temp = childin(i);
    [row,col] = find(locCode == i);
    switch temp
        case 0
            T_EC(row,col)=T_EC(row,col)+1;
        case 1
            row = row - 1;
            T_EC(row,col)=T_EC(row,col)+1;
            T_ED(row,col)=T_ED(row,col)+1;
        case 2
            col = col -1;
            T_EC(row,col)=T_EC(row,col)+1;
            T_ED(row,col)=T_ED(row,col)+1;
        case 3
            row = row - 1;
            col = col - 1;
            T_EC(row,col)=T_EC(row,col)+1;
            T_ED(row,col)=T_ED(row,col)+2;
    end
end
EC=log2(T_EC);
s = sum(EC(:));
if s>0 & EC(1,1)>0 & EC(1,2)>0 & EC(2,1)>0 & EC(2,2)>0
    R_2Dbin(nn,1)=length(find(EC>0))/9;
ED=T_ED./T_EC;
Unit_CD=ED./EC; %EC./ED;
new_mapList(nn,:)=childin;
EC_List{1,nn}= EC;
ED_List{1,nn}= ED;
Unit_CD_List{1,n}= Unit_CD;
nn=nn+1;
end 
end
new_mapList=new_mapList(1:nn-1,:);
EC_List= EC_List(1:nn-1);
ED_List= ED_List(1:nn-1);
Unit_CD_List= Unit_CD_List(1:nn-1);
R_2Dbin=R_2Dbin(1:nn-1,1);

[RVal,RID]=sort(R_2Dbin,'descend');
%选择bin利用率最高的映射
new_mapList=new_mapList(RID(find(RVal==RVal(1))),:);
EC_List= EC_List(RID(find(RVal==RVal(1))));
ED_List= ED_List(RID(find(RVal==RVal(1))));
Unit_CD_List= Unit_CD_List(RID(find(RVal==RVal(1))));
end
