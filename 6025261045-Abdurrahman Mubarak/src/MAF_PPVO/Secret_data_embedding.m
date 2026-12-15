function [stego,num,info]=Secret_data_embedding(I,Fron_ERR,Fron_ID_OP,Back_ERR,Back_ID_OP,mapList,EC_List,ED_List,Fron_Sig,Back_Sig,Secret_L,msg,fixedMapID)
%输入：I Original Image Pre_V Predicted Value ERR Prediction Error ID_OP
%Position

%ERR=[Fron_ERR;Back_ERR];%Complete Prediction Error
% Choosing the best mapping
% [mapList,EC_List,Unit_CD_List,ED_List]= Construct_Map;%Build a map
% Map_N=length(Unit_CD_List); %The number of valid 2D mapping
if nargin>=13 && ~isempty(fixedMapID)
    Best_Map_ID=fixedMapID;
else
    [Best_Map_ID,Best_Map_CD]=Select_optimal_3mapping(Fron_ERR,Back_ERR,EC_List,ED_List,Secret_L);
end
  % [Best_Map_ID,Best_Map_CD]=Select_optimal_mapping(Fron_ERR,Back_ERR,EC_List,ED_List,Secret_L);%The prediction error sequence must be sorted according to the complexity values, 
  % only then is choosing a 2D mapping effective.
 % Best_Map_ID=128;
Opmit_Map=mapList(Best_Map_ID,:);%18  Optimal Mapping 18 Most classic Method 129
[flag,Map] = Build_Map(Opmit_Map);  %Membangun 2D mapping
% [IDC,IDR]=find(ERR((-3<ERR)&&(ERR<2))); %Mencari galat predictor yang
% dapat dipasangkan
stego=I;
if nargin<12 || isempty(msg), msg=round(rand(1,Secret_L+2)); end  %当前messlen下随机产生嵌入比特
num=1; %嵌入的容量
%ERR_L= length(Fron_ERR);  % 预测误差的长度
 ERR_L=min(length(Fron_ERR),length(Back_ERR));
Fron_ID=Fron_ID_OP(:,1:2); %前半像素位置
Back_ID=Back_ID_OP(:,1:2); %前半像素位置
eX= inf;eY= inf;
n1=0;n2=0;n3=0;n4=0;n5=0;n6=0;n7=0;n8=0;n9=0;fn=1;n10=0;
bb=1;bb2=0;%后半预测误差的计数
% for i=1:ERR_L
while fn<(ERR_L)
    Modify_Sig=zeros(1,2);
    % TERR=Fron_ERR(i);
    while (eX== inf)
        % XRID=Fron_CP_ID(n5);
        XRID=fn;
    TERR=Fron_ERR(XRID);
    if (-4<TERR)&(TERR<3)& eX== inf %(-2<TERR)&(TERR<3)
        eX=TERR;
        Row1=Fron_ID(XRID,1);
        Col1=Fron_ID(XRID,2);
        Modify_Sig(1,1)=Fron_Sig(XRID,1);
        fn=fn+1;
    elseif (-3>TERR)| (TERR>2)
        Row1=Fron_ID(XRID,1);
        Col1=Fron_ID(XRID,2);
        F_Sig=Fron_Sig(XRID);
        stego(Row1,Col1) = stego(Row1,Col1)+F_Sig;%+sign(TERR)*1;
        n10=n10+1;
        fn=fn+1;
    end
        if eX~= inf
           break; %执行完一个对后跳出当前循环
        end
         if fn>=(ERR_L)
           break; %执行完一个对后跳出当前循环
        end
    end

    while (eY== inf)  %(eX~= inf) & (eY== inf)
        % YRID=Back_CP_ID(bb);
        YRID=bb;
        B_TERR=Back_ERR(YRID);
        if (-4<B_TERR)&(B_TERR<3)& eY== inf
            eY=B_TERR;
            Row2=Back_ID(YRID,1);
            Col2=Back_ID(YRID,2);
             Modify_Sig(1,2)=Back_Sig(YRID,1);
            bb=bb+1;
        elseif (-3>B_TERR)| (B_TERR>2)
            Row2=Back_ID(YRID,1);
            Col2=Back_ID(YRID,2);
            B_Sig=Back_Sig(YRID); % PERBAIKAN: sebelumnya XRID (indeks sisi Fron)
            stego(Row2,Col2) = stego(Row2,Col2)+B_Sig;%sign(B_TERR)*1
            bb2=bb2+1;
            bb=bb+1;
        end
        if eY~= inf
           break; %执行完一个对后跳出当前循环
        end
        if bb>=ERR_L
           break; %执行完一个对后跳出当前循环
        end
    end

    if  (eX~= inf) & (eY~= inf)
        e1=eX;
        e2=eY;
        e1=abs(e1+0.5); % 为了使得数据对称
        e2=abs(e2+0.5);
        % if eX==0
        %      eX=1; %让符号位不为0
        %  end
        %  if eY==0
        %      eY=1;%让符号位不为0
        %  end

        if e1 == 0.5 & e2 == 0.5
            A=Map{1};
            n1=n1+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 0.5 & e2 == 1.5  %第二个位置
           A=Map{2};
           % A=B;
           n2=n2+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
           eX= inf;eY= inf;
        elseif e1== 0.5 & e2 == 2.5 %5 %第5个位置
           A=Map{5};
           % A=B;
           n5=n5+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 1.5 & e2 == 0.5   %第三个位置
           A=Map{3};
           % A=CC;
           n3=n3+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 2.5 & e2 == 0.5 %6   %第6个位置
            A=Map{6};
           % A=CC;
           n6=n6+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 1.5 & e2 == 1.5   %低四个位置
           A=Map{4};
           % A=D;
           n4=n4+1;
             [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
             eX= inf;eY= inf;
        elseif e1 == 1.5 & e2 == 2.5 %7
             A=Map{7};
           % A=CC;
           n7=n7+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 2.5 & e2 == 1.5 %8
             A=Map{8};
           % A=CC;
           n8=n8+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        elseif e1 == 2.5 & e2 == 2.5 %9
            A=Map{9};
           % A=CC;
           n9=n9+1;
           [stego,num]=embedding(A,stego,num,msg,Row1,Col1,Row2,Col2,Modify_Sig);
        eX= inf;eY= inf;
        end

       % break; %执行完一个对后跳出当前循环
    end

    % if num>=Secret_L 
    %     break;
    % % end
    % break; %执行完一个对后跳出当前循环
    % end

    if num>=Secret_L 
        break;
    end
    if fn>=(ERR_L)
           break; %执行完一个对后跳出当前循环
    end
    if bb>=ERR_L
           break; %执行完一个对后跳出当前循环
    end
end
% informasi untuk dekoder
info.fn_end=fn; info.bb_end=bb; info.mapID=Best_Map_ID; info.map=Opmit_Map;
info.bits=msg(1:num-1);
end

function [flag,childout] = Build_Map(childin)
%构造映射  看1，2，3，4 4个点每个点有多少个射出方向，代表了这个点的嵌入容量
locCode = [10 12 14 16;
    5  7  9 15;
    2  4  8 13;
    1  3  6 11];  %第一象限标号，左下角为（0,0）
locCode = rot90(locCode,3);  %顺时针旋转90度
%以第一象限为例
%0:该点的入边为x,y;  自输入
%1:入边为x,y-1; 向右边 x轴方向
%2:x-1,y; 向上y轴方向
%3:x-1,y-1  对角
% locCode = [5  7  9;
%     2  4  8;
%     1  3  6];  %第一象限标号，左下角为（0,0）
% locCode = rot90(locCode,3);  %顺时针旋转90度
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
    
    startBin = locCode(row,col);  %从A入射道B的 A
    childout{1,startBin} = [childout{1,startBin} temp];
end
    
end



function [stego_dct,num]=embedding(A,stego_dct,num,msg,Row1,Col1,Row2,Col2,Modify_Sig)

                       if  isequaln(sort(A), sort([0 1 2]))
                           if msg(num) == 1 && msg(num+1) ==0
                               stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1); num = num+2;
                           elseif msg(num) == 1 && msg(num+1) ==1
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2); num = num+2;
                           else
                               num = num+1;
                           end
                       elseif isequaln(sort(A), sort([0 1 3]))
                           if msg(num) == 1 && msg(num+1) ==0
                           stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1); num = num+2;
                           elseif msg(num) == 1 && msg(num+1) ==1
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2); 
                               stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                               num = num+2;
                           else
                               num = num+1;
                           end
                       elseif isequaln(sort(A), sort([0 2 3]))
                           if msg(num) == 1 && msg(num+1) ==0
                                stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                                 stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                                num = num+2;
                           elseif msg(num) == 1 && msg(num+1) ==1
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                               num = num+2;
                           else
                               num = num+1;
                           end
                        elseif isequaln(sort(A), sort([1 2 3]))
                            if msg(num) == 1 && msg(num+1) ==0
                               stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                                num = num+2;
                           elseif msg(num) == 1 && msg(num+1) ==1
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                                stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                               num = num+2;
                           else
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                               num = num+1;
                            end
                       elseif isequaln(sort(A), sort([0 1]))
                           if msg(num) == 0
                             stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                             num = num+1;
                           else
                               num = num+1;
                           end
                       elseif isequaln(sort(A), sort([0 2]))
                           if msg(num) == 0
                              stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                              num = num+1;
                           else
                               num = num+1;
                           end
                       elseif isequaln(sort(A), sort([0 3]))
                           if msg(num) == 0
                             stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                            stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                             num = num+1;
                           else
                               num = num+1;
                           end
                       elseif isequaln(sort(A), sort([1 2]))
                            if msg(num) == 0
                             stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                             num = num+1;
                            else
                                stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                                num = num+1;
                           end
                       elseif isequaln(sort(A), sort([1 3]))
                           if msg(num) == 0
                             stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                             num = num+1;
                            else
                               stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2); 
                             stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                                num = num+1;
                           end
                       elseif isequaln(sort(A), sort([2 3]))
                           if msg(num) == 0
                             stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                             stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                             num = num+1;
                            else
                                stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                                num = num+1;
                           end
                       elseif isequaln(sort(A), sort([0]))
                       
                       elseif isequaln(sort(A), sort([1]))
                           stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                       elseif isequaln(sort(A), sort([2]))
                           stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                       elseif isequaln(sort(A), sort([3]))
                           stego_dct(Row2,Col2) = stego_dct(Row2,Col2)+Modify_Sig(2);
                           stego_dct(Row1,Col1) = stego_dct(Row1,Col1)+Modify_Sig(1);
                       end
end

