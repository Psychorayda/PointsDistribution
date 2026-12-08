(() => {
  "use strict";

  const PAGE_SIZE = 50;

  const STATUS_OPTIONS = [
    { value: "all", label: "全部状态" },
    { value: "normal", label: "正常" },
    { value: "pending", label: "待审核异常" },
    { value: "cleared", label: "已排除异常" },
  ];

  const formatPrice = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number) ? String(value) : number.toFixed(2);
  };

  const formatPoints = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN");
  };

  const formatQty = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN", { maximumFractionDigits: 6 });
  };

  const formatSignedQty = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    const sign = number > 0 ? "+" : "";
    return (
      sign +
      number.toLocaleString("zh-CN", { maximumFractionDigits: 6 })
    );
  };

  const formatShare = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number) ? String(value) : `${number.toFixed(1)}%`;
  };

  const formatDeltaPct = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    const sign = number > 0 ? "+" : "";
    return `${sign}${number.toFixed(1)}%`;
  };

  const formatText = (value) =>
    value === null || value === undefined || value === ""
      ? "—"
      : String(value);

  const MODULE_CONFIGS = {
    product: {
      key: "product",
      label: "商品信息",
      apiBase: "/api",
      uploadEndpoint: "/api/upload",
      queryEndpoint: (versionId) =>
        `/api/versions/${versionId}/products/query`,
      reviewEndpoint: (recordId) => `/api/products/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/versions/${versionId}/export`,
      searchPlaceholder: "搜索编码、名称、品牌或条码",
      uploadTitle: "上传商品数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个商品管理导出文件",
      minWidth: 1180,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "manufacturer",
          label: "全部厂家",
          optionKey: "manufacturers",
        },
        {
          key: "price_class",
          label: "全部价类",
          optionKey: "price_classes",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "col-rowno num",
          format: (value) => String(value),
        },
        {
          key: "code",
          label: "卷烟编码",
          sort: "code",
          className: "col-code mono",
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "col-name name-cell",
          format: formatText,
        },
        {
          key: "manufacturer",
          label: "厂家简称",
          sort: "manufacturer",
          className: "col-manufacturer",
          format: formatText,
        },
        {
          key: "brand",
          label: "品牌名称",
          sort: "brand",
          className: "col-brand",
          format: formatText,
        },
        {
          key: "pack_barcode",
          label: "包条形码",
          sort: "pack_barcode",
          className: "col-barcode mono",
          format: formatText,
        },
        {
          key: "carton_barcode",
          label: "条条形码",
          sort: "carton_barcode",
          className: "col-barcode mono",
          format: formatText,
        },
        {
          key: "transfer_price",
          label: "工商调拨价",
          sort: "transfer_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "wholesale_price",
          label: "统一批发价",
          sort: "wholesale_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "retail_price",
          label: "建议零售价",
          sort: "retail_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "price_class",
          label: "卷烟价类",
          sort: "price_class",
          className: "col-class",
          type: "chip",
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部商品",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "厂家数量",
          value: summary.manufacturer_count,
          tone: "blue",
          hint: "去重统计",
        },
      ],
      detailFields: (item) => [
        { label: "卷烟编码", value: formatText(item.code), mono: true },
        { label: "卷烟价类", value: formatText(item.price_class) },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        { label: "厂家简称", value: formatText(item.manufacturer) },
        { label: "品牌名称", value: formatText(item.brand) },
        { label: "包条形码", value: formatText(item.pack_barcode), mono: true },
        {
          label: "条条形码",
          value: formatText(item.carton_barcode),
          mono: true,
        },
        { label: "工商调拨价", value: formatPrice(item.transfer_price) },
        { label: "统一批发价", value: formatPrice(item.wholesale_price) },
        { label: "建议零售价", value: formatPrice(item.retail_price) },
      ],
    },
    customer: {
      key: "customer",
      label: "客户积分",
      apiBase: "/api/customer",
      uploadEndpoint: "/api/customer/upload",
      queryEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/customer/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/export`,
      searchPlaceholder: "搜索客户编码、名称、区县或客户经理",
      uploadTitle: "上传客户积分",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个客户积分查询导出文件",
      minWidth: 1580,
      titleOf: (item) => item.customer_name || "未命名客户",
      subtitleOf: (item) =>
        `客户编码 ${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "district",
          label: "全部区县",
          optionKey: "districts",
        },
        {
          key: "tier_text",
          label: "全部档位",
          optionKey: "tiers",
        },
        {
          key: "business_type",
          label: "全部业态",
          optionKey: "business_types",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "num",
          width: 56,
          format: (value) => String(value),
        },
        {
          key: "customer_code",
          label: "客户编码",
          sort: "customer_code",
          className: "mono",
          width: 132,
          format: formatText,
        },
        {
          key: "customer_name",
          label: "客户名称",
          sort: "customer_name",
          className: "name-cell",
          width: 96,
          format: formatText,
        },
        {
          key: "district",
          label: "所属区县",
          sort: "district",
          width: 168,
          format: formatText,
        },
        {
          key: "market_dept",
          label: "市场部",
          sort: "market_dept",
          width: 140,
          format: formatText,
        },
        {
          key: "manager_name",
          label: "客户经理",
          sort: "manager_name",
          width: 96,
          format: formatText,
        },
        {
          key: "tier_text",
          label: "档位",
          sort: "tier_value",
          width: 82,
          format: formatText,
        },
        {
          key: "business_type",
          label: "业态",
          sort: "business_type",
          width: 104,
          format: formatText,
        },
        {
          key: "earned_points",
          label: "累计获得积分",
          sort: "earned_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "used_points",
          label: "累计使用积分",
          sort: "used_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "expired_points",
          label: "累计过期积分",
          sort: "expired_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "available_points",
          label: "当前可用积分",
          sort: "available_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "expiring_points",
          label: "即将过期积分",
          sort: "expiring_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部客户",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "区县数量",
          value: summary.district_count,
          tone: "blue",
          hint: `客户经理 ${summary.manager_count} 人`,
        },
      ],
      detailFields: (item) => [
        {
          label: "客户编码",
          value: formatText(item.customer_code),
          mono: true,
        },
        { label: "档位", value: formatText(item.tier_text) },
        { label: "客户名称", value: formatText(item.customer_name), wide: true },
        { label: "所属区县", value: formatText(item.district) },
        { label: "市场部", value: formatText(item.market_dept) },
        { label: "客户经理", value: formatText(item.manager_name) },
        { label: "业态", value: formatText(item.business_type) },
        { label: "累计获得积分", value: formatPoints(item.earned_points) },
        { label: "累计使用积分", value: formatPoints(item.used_points) },
        { label: "累计过期积分", value: formatPoints(item.expired_points) },
        { label: "当前可用积分", value: formatPoints(item.available_points) },
        { label: "即将过期积分", value: formatPoints(item.expiring_points) },
      ],
    },
    archive: {
      key: "archive",
      label: "客户档案",
      apiBase: "/api/archive",
      uploadEndpoint: "/api/archive/upload",
      queryEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/archive/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/export`,
      searchPlaceholder: "搜索许可证号、客户名称、编码或市场部",
      uploadTitle: "上传客户档案",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个客户档案维护导出文件",
      minWidth: 2600,
      titleOf: (item) =>
        item.customer_name || item.license_no || "未命名客户",
      subtitleOf: (item) =>
        `许可证号 ${item.license_no || "—"} · 客户编码 ` +
        `${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "market_dept",
          label: "全部市场部",
          optionKey: "market_depts",
        },
        {
          key: "business_type",
          label: "全部经营业态",
          optionKey: "business_types",
        },
        {
          key: "terminal_category",
          label: "全部终端类别",
          optionKey: "terminal_categories",
        },
        {
          key: "business_district",
          label: "全部商圈类型",
          optionKey: "business_districts",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "num",
          width: 56,
          format: (value) => String(value),
        },
        {
          key: "license_no",
          label: "许可证号",
          sort: "license_no",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "customer_name",
          label: "客户名称",
          sort: "customer_name",
          className: "name-cell",
          width: 92,
          format: formatText,
        },
        {
          key: "customer_code",
          label: "客户编码",
          sort: "customer_code",
          className: "mono",
          width: 132,
          format: formatText,
        },
        {
          key: "tier_text",
          label: "客户分档",
          sort: "tier_value",
          width: 84,
          format: formatText,
        },
        {
          key: "order_cycle",
          label: "订货周期",
          sort: "order_cycle",
          width: 78,
          format: formatText,
        },
        {
          key: "order_week",
          label: "订货周次",
          sort: "order_week",
          width: 72,
          format: formatText,
        },
        {
          key: "terminal_level",
          label: "终端层级大类",
          sort: "terminal_level",
          width: 108,
          format: formatText,
        },
        {
          key: "terminal_category",
          label: "终端类别",
          sort: "terminal_category",
          width: 116,
          format: formatText,
        },
        {
          key: "business_type",
          label: "经营业态",
          sort: "business_type",
          width: 96,
          format: formatText,
        },
        {
          key: "market_type",
          label: "市场类型",
          sort: "market_type",
          width: 76,
          format: formatText,
        },
        {
          key: "market_subtype",
          label: "市场类型细分",
          sort: "market_subtype",
          width: 100,
          format: formatText,
        },
        {
          key: "market_dept",
          label: "市场部",
          sort: "market_dept",
          width: 130,
          format: formatText,
        },
        {
          key: "business_status",
          label: "经营状态",
          sort: "business_status",
          width: 76,
          format: formatText,
        },
        {
          key: "is_cloud_pos",
          label: "是否云POS户",
          sort: "is_cloud_pos",
          width: 92,
          format: formatText,
        },
        {
          key: "business_district",
          label: "商圈类型",
          sort: "business_district",
          width: 92,
          format: formatText,
        },
        {
          key: "national_market_type",
          label: "(国)市场类型",
          width: 104,
          format: formatText,
        },
        {
          key: "national_urban_rural_code",
          label: "(国)城乡分类代码",
          width: 120,
          format: formatText,
        },
        {
          key: "national_business_type",
          label: "(国)业态类型",
          width: 100,
          format: formatText,
        },
        {
          key: "national_business_subtype",
          label: "(国标)业态细分",
          width: 120,
          format: formatText,
        },
        {
          key: "national_business_district",
          label: "(国)商圈类型",
          width: 104,
          format: formatText,
        },
        {
          key: "is_national_collection_point",
          label: "是否国家局信息采集点",
          width: 140,
          format: formatText,
        },
        {
          key: "gis_lng",
          label: "GIS经度",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "gis_lat",
          label: "GIS纬度",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 88,
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部客户",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "市场部数量",
          value: summary.market_dept_count,
          tone: "blue",
          hint: `云POS ${summary.cloud_pos_count} 户`,
        },
      ],
      detailFields: (item) => [
        {
          label: "许可证号",
          value: formatText(item.license_no),
          mono: true,
        },
        {
          label: "客户编码",
          value: formatText(item.customer_code),
          mono: true,
        },
        {
          label: "客户名称",
          value: formatText(item.customer_name),
          wide: true,
        },
        { label: "客户分档", value: formatText(item.tier_text) },
        { label: "市场部", value: formatText(item.market_dept) },
        { label: "经营状态", value: formatText(item.business_status) },
        { label: "订货周期", value: formatText(item.order_cycle) },
        { label: "订货周次", value: formatText(item.order_week) },
        { label: "终端层级大类", value: formatText(item.terminal_level) },
        { label: "终端类别", value: formatText(item.terminal_category) },
        { label: "经营业态", value: formatText(item.business_type) },
        { label: "市场类型", value: formatText(item.market_type) },
        { label: "市场类型细分", value: formatText(item.market_subtype) },
        { label: "是否云POS户", value: formatText(item.is_cloud_pos) },
        { label: "商圈类型", value: formatText(item.business_district) },
        { label: "(国)市场类型", value: formatText(item.national_market_type) },
        {
          label: "(国)城乡分类代码",
          value: formatText(item.national_urban_rural_code),
        },
        { label: "(国)业态类型", value: formatText(item.national_business_type) },
        {
          label: "(国标)业态细分",
          value: formatText(item.national_business_subtype),
        },
        {
          label: "(国)商圈类型",
          value: formatText(item.national_business_district),
        },
        {
          label: "是否国家局信息采集点",
          value: formatText(item.is_national_collection_point),
          wide: true,
        },
        { label: "GIS经度", value: formatText(item.gis_lng), mono: true },
        { label: "GIS纬度", value: formatText(item.gis_lat), mono: true },
      ],
    },
    inventory: {
      key: "inventory",
      label: "商品库存",
      apiBase: "/api/inventory",
      uploadEndpoint: "/api/inventory/upload",
      queryEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/inventory/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/export`,
      searchPlaceholder: "搜索卷烟编码或名称",
      uploadTitle: "上传库存数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      uploadNote: "上传后需选择本次库存版本日期",
      emptyText: "请先上传一个库存查询导出文件",
      needsDate: true,
      history: true,
      minWidth: 1120,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "序号",
          sort: "row_no",
          className: "num",
          width: 62,
          format: (value) => String(value),
        },
        {
          key: "code",
          label: "卷烟编码",
          sort: "code",
          className: "mono",
          width: 128,
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "name-cell",
          width: 250,
          format: formatText,
        },
        {
          key: "qty",
          label: "总可用数（箱）",
          sort: "qty",
          className: "num",
          width: 140,
          format: formatQty,
        },
        {
          key: "rank",
          label: "排名",
          sort: "rank",
          className: "num",
          width: 70,
          format: (value) => (value === null || value === undefined ? "—" : String(value)),
        },
        {
          key: "share_pct",
          label: "占比",
          sort: "share_pct",
          className: "num",
          width: 80,
          format: formatShare,
        },
        {
          key: "prev_qty",
          label: "上期库存",
          sort: "prev_qty",
          className: "num",
          width: 118,
          format: formatQty,
        },
        {
          key: "delta",
          label: "变化量",
          sort: "delta",
          className: "num",
          width: 118,
          type: "delta",
          format: (value, item) => {
            if (item.is_new) {
              return "新增";
            }
            if (!item.has_prev) {
              return "—";
            }
            return formatSignedQty(value);
          },
        },
        {
          key: "delta_pct",
          label: "变化率",
          sort: "delta_pct",
          className: "num",
          width: 96,
          type: "delta",
          format: (value, item) => {
            if (item.is_new) {
              return "—";
            }
            if (!item.has_prev) {
              return "—";
            }
            return formatDeltaPct(value);
          },
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
        },
      ],
      summaryCards: (summary) => {
        const hasPrev = Boolean(summary.prev_version_key);
        const delta = summary.delta_total;
        return [
          {
            label: "总库存（箱）",
            value: formatQty(summary.total_qty),
            tone: "blue",
            hint: "全部 SKU 可用库存合计",
          },
          {
            label: "SKU 数量",
            value: summary.sku_count ?? summary.total_rows,
            tone: "",
            hint: "有库存的商品数",
          },
          {
            label: "较上期净变化",
            value: hasPrev ? formatSignedQty(delta) : "—",
            tone: !hasPrev
              ? "gray"
              : delta > 0
                ? "red"
                : delta < 0
                  ? "green"
                  : "gray",
            hint: hasPrev
              ? `对比 ${formatVersion(summary.prev_version_key)}`
              : "暂无上期版本",
          },
          {
            label: "新增 SKU",
            value: hasPrev ? summary.new_sku_count : "—",
            tone: "blue",
            hint: "上期无、本期有",
          },
          {
            label: "断货 / 消失",
            value: hasPrev ? summary.removed_sku_count : "—",
            tone: "gray",
            hint: "上期有、本期无",
          },
        ];
      },
      detailFields: (item) => [
        { label: "卷烟编码", value: formatText(item.code), mono: true },
        {
          label: "总可用数（箱）",
          value: formatQty(item.qty),
        },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        {
          label: "当前排名",
          value:
            item.rank === null || item.rank === undefined
              ? "—"
              : `第 ${item.rank} 名`,
        },
        { label: "库存占比", value: formatShare(item.share_pct) },
        {
          label: "上期库存",
          value: item.has_prev
            ? item.is_new
              ? "上期无"
              : formatQty(item.prev_qty)
            : "暂无上期版本",
        },
        {
          label: "变化量（箱）",
          value: item.is_new
            ? "新增"
            : item.has_prev
              ? formatSignedQty(item.delta)
              : "—",
        },
        {
          label: "变化率",
          value:
            item.has_prev && !item.is_new
              ? formatDeltaPct(item.delta_pct)
              : "—",
        },
      ],
    },
  };

  const state = {
    module: "product",
    initialized: false,
    versions: [],
    activeVersionId: null,
    summary: null,
    total: 0,
    page: 1,
    pageSize: PAGE_SIZE,
    filters: {},
    sort: { field: "row_no", order: "asc" },
  };

  let viewSeq = 0;
  let deleteTarget = null;
  let toastTimer = null;
  let uploading = false;
  let pendingUploadFile = null;

  const $ = (id) => document.getElementById(id);
  const els = {
    uploadTrigger: $("uploadTrigger"),
    fileInput: $("fileInput"),
    versionCount: $("versionCount"),
    versionList: $("versionList"),
    versionTitle: $("versionTitle"),
    versionMeta: $("versionMeta"),
    exportBtn: $("exportBtn"),
    summaryCards: $("summaryCards"),
    reasonBar: $("reasonBar"),
    searchInput: $("searchInput"),
    filterGroup: $("filterGroup"),
    resetFilters: $("resetFilters"),
    tableHeadRow: $("tableHeadRow"),
    tableBody: $("tableBody"),
    dataTable: $("dataTable"),
    tablePanel: document.querySelector(".table-panel"),
    emptyState: $("emptyState"),
    emptyTitle: $("emptyTitle"),
    emptyText: $("emptyText"),
    pageInfo: $("pageInfo"),
    prevPage: $("prevPage"),
    nextPage: $("nextPage"),
    loadingOverlay: $("loadingOverlay"),
    drawerOverlay: $("drawerOverlay"),
    drawerTitle: $("drawerTitle"),
    drawerSubtitle: $("drawerSubtitle"),
    drawerBody: $("drawerBody"),
    drawerClose: $("drawerClose"),
    confirmOverlay: $("confirmOverlay"),
    confirmText: $("confirmText"),
    confirmCancel: $("confirmCancel"),
    confirmDelete: $("confirmDelete"),
    dateOverlay: $("dateOverlay"),
    dateInput: $("dateInput"),
    dateCancel: $("dateCancel"),
    dateConfirm: $("dateConfirm"),
    toast: $("toast"),
    moduleButtons: Array.from(document.querySelectorAll(".module-btn")),
    uploadTitle: document.querySelector("#uploadTrigger .upload-title"),
    uploadHint: document.querySelector("#uploadTrigger .upload-hint"),
    uploadNote: document.querySelector("#uploadTrigger .upload-note"),
  };

  const TRASH_ICON = `
    <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
      <path d="M4 7h16M9 7V5h6v2M7 7l1 12h8l1-12M10 11v5M14 11v5"
            fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;

  function config() {
    return MODULE_CONFIGS[state.module];
  }

  async function api(path, options = {}) {
    const response = await fetch(path, options);
    if (!response.ok) {
      let message = `请求失败（${response.status}）`;
      try {
        const data = await response.json();
        if (typeof data.detail === "string") {
          message = data.detail;
        } else if (data.detail) {
          message = JSON.stringify(data.detail);
        }
      } catch {
        /* 保留默认错误信息 */
      }
      throw new Error(message);
    }
    if (response.status === 204) {
      return null;
    }
    return response.json();
  }

  function formatVersion(key) {
    if (!/^\d{14}$/.test(key || "")) {
      return key || "";
    }
    return (
      `${key.slice(0, 4)}-${key.slice(4, 6)}-${key.slice(6, 8)} ` +
      `${key.slice(8, 10)}:${key.slice(10, 12)}:${key.slice(12, 14)}`
    );
  }

  function statusInfo(item) {
    if (item.review_status === "待审核") {
      return { label: "待审核", className: "badge-danger" };
    }
    return { label: "正常", className: "badge-success" };
  }

  function makeBadge(item) {
    const info = statusInfo(item);
    const badge = document.createElement("span");
    badge.className = `badge ${info.className}`;
    badge.textContent = info.label;
    return badge;
  }

  function toast(message, type = "success", duration = 3800) {
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    els.toast.textContent = message;
    els.toast.className = `toast${type === "error" ? " is-error" : ""}`;
    toastTimer = setTimeout(() => {
      els.toast.classList.add("hidden");
    }, duration);
  }

  function setLoading(show) {
    els.loadingOverlay.classList.toggle("hidden", !show);
  }

  function setControlsEnabled(enabled) {
    els.exportBtn.disabled = !enabled;
    els.searchInput.disabled = !enabled;
    els.resetFilters.disabled = !enabled;
    els.filterGroup
      .querySelectorAll("select")
      .forEach((select) => (select.disabled = !enabled));
  }

  function setTableEmpty(show, title = "", text = "") {
    els.emptyState.classList.toggle("hidden", !show);
    els.tablePanel.classList.toggle("is-empty", show);
    if (show) {
      els.emptyTitle.textContent = title;
      els.emptyText.textContent = text;
    }
  }

  function refreshSortMarks() {
    els.tableHeadRow
      .querySelectorAll("th[data-sort]")
      .forEach((th) => {
        const oldMark = th.querySelector(".sort-mark");
        if (oldMark) {
          oldMark.remove();
        }
        th.removeAttribute("aria-sort");
        if (th.dataset.sort === state.sort.field) {
          th.setAttribute(
            "aria-sort",
            state.sort.order === "asc" ? "ascending" : "descending"
          );
          const mark = document.createElement("span");
          mark.className = "sort-mark";
          mark.textContent = state.sort.order === "asc" ? "▲" : "▼";
          th.append(mark);
        }
      });
  }

  function defaultFilters() {
    const filters = { search: "" };
    for (const filter of config().filters) {
      filters[filter.key] = filter.key === "status" ? "all" : "";
    }
    return filters;
  }

  // ---------- module / header ----------

  function setUploading(show) {
    uploading = show;
    els.uploadTrigger.classList.toggle("is-uploading", show);
    els.moduleButtons.forEach((button) => (button.disabled = show));
    if (show) {
      els.uploadTitle.textContent = "正在解析文件…";
      els.uploadHint.textContent = "请稍候，正在清洗并写入本地数据库";
    } else {
      els.uploadTitle.textContent = config().uploadTitle;
      els.uploadHint.textContent = config().uploadHint;
    }
  }

  function updateModuleUI() {
    for (const button of els.moduleButtons) {
      const active = button.dataset.module === state.module;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    }
    els.searchInput.placeholder = config().searchPlaceholder;
    els.uploadNote.textContent =
      config().uploadNote || "按文件名时间戳自动生成版本";
    document.title = `${config().label} · 数据管理`;
    setUploading(false);
  }

  function renderTableHead() {
    els.tableHeadRow.replaceChildren();
    els.dataTable.style.minWidth = `${config().minWidth}px`;

    for (const column of config().columns) {
      const th = document.createElement("th");
      th.textContent = column.label;
      if (column.className) {
        th.className = column.className;
      }
      if (column.width) {
        th.style.width = `${column.width}px`;
      }
      if (column.sort) {
        th.dataset.sort = column.sort;
        th.tabIndex = 0;
        th.setAttribute("role", "button");
        th.addEventListener("click", () => changeSort(column.sort));
        th.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            changeSort(column.sort);
          }
        });
      }
      els.tableHeadRow.append(th);
    }
    refreshSortMarks();
  }

  function changeSort(field) {
    if (state.sort.field === field) {
      state.sort.order = state.sort.order === "asc" ? "desc" : "asc";
    } else {
      state.sort.field = field;
      state.sort.order = "asc";
    }
    state.page = 1;
    refreshRecordsOnly();
  }

  async function activateModule(moduleKey) {
    if (state.module === moduleKey && state.initialized) {
      return;
    }
    state.module = moduleKey;
    state.initialized = true;
    state.versions = [];
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    state.sort = { field: "row_no", order: "asc" };
    state.filters = defaultFilters();
    viewSeq += 1;

    closeDrawer();
    closeConfirm();
    closeDateModal();
    updateModuleUI();
    renderTableHead();
    renderVersions();
    renderFilterOptions(null);
    clearView();
    await loadVersions();
  }

  // ---------- versions ----------

  function renderVersions() {
    els.versionCount.textContent = String(state.versions.length);
    els.versionList.replaceChildren();

    if (!state.versions.length) {
      const empty = document.createElement("div");
      empty.className = "side-empty";
      empty.textContent = "暂无数据版本";
      els.versionList.append(empty);
      return;
    }

    for (const version of state.versions) {
      const item = document.createElement("div");
      item.className = "version-item";
      if (version.id === state.activeVersionId) {
        item.classList.add("active");
      }
      item.tabIndex = 0;
      item.setAttribute("role", "button");
      item.setAttribute(
        "aria-label",
        `查看 ${formatVersion(version.version_key)} 数据版本`
      );

      const top = document.createElement("div");
      top.className = "version-top";

      const time = document.createElement("span");
      time.className = "version-time";
      time.textContent = formatVersion(version.version_key);

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除此版本";
      deleteButton.setAttribute("aria-label", "删除此版本");
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", (event) => {
        event.stopPropagation();
        askDeleteVersion(version);
      });

      top.append(time, deleteButton);

      const file = document.createElement("div");
      file.className = "version-file";
      file.textContent = version.source_filename;
      file.title = version.source_filename;

      const chips = document.createElement("div");
      chips.className = "version-chips";
      chips.append(miniChip(`总 ${version.total_rows}`));
      if (version.pending_rows > 0) {
        chips.append(miniChip(`待审 ${version.pending_rows}`, true));
      }
      if (state.module === "customer") {
        chips.append(miniChip(`区县 ${version.district_count}`));
      } else if (state.module === "archive") {
        chips.append(miniChip(`市场部 ${version.market_dept_count}`));
      } else if (state.module === "inventory") {
        chips.append(miniChip(`库存 ${formatQty(version.total_qty)} 箱`));
      } else {
        chips.append(miniChip(`厂家 ${version.manufacturer_count}`));
      }

      item.append(top, file, chips);
      item.addEventListener("click", () => selectVersion(version.id));
      item.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectVersion(version.id);
        }
      });

      els.versionList.append(item);
    }
  }

  function miniChip(text, warn = false) {
    const chip = document.createElement("span");
    chip.className = `mini-chip${warn ? " warn" : ""}`;
    chip.textContent = text;
    return chip;
  }

  function updateHeader(summary) {
    els.versionTitle.textContent = formatVersion(summary.version_key);
    els.versionMeta.textContent =
      `${config().label} · ${summary.source_filename} · ` +
      `上传于 ${summary.uploaded_at} · 共 ${summary.total_rows} 条记录`;
  }

  function clearView() {
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    els.versionTitle.textContent = "数据管理";
    els.versionMeta.textContent =
      `${config().label} · 上传或选择一个数据版本开始查看`;
    els.summaryCards.replaceChildren();
    els.reasonBar.classList.add("hidden");
    els.reasonBar.replaceChildren();
    els.tableBody.replaceChildren();
    els.pageInfo.textContent = "—";
    els.prevPage.disabled = true;
    els.nextPage.disabled = true;
    setControlsEnabled(false);
    setTableEmpty(true, "还没有数据版本", config().emptyText);
  }

  async function loadVersions(selectId = null) {
    const moduleKey = state.module;
    let versions;
    try {
      versions = await api(`${config().apiBase}/versions`);
    } catch (error) {
      toast(`无法读取版本列表：${error.message}`, "error", 6000);
      return;
    }
    if (moduleKey !== state.module) {
      return;
    }

    state.versions = versions;
    renderVersions();

    if (!versions.length) {
      clearView();
      return;
    }

    let targetId = selectId;
    if (!targetId) {
      const stillExists = versions.some(
        (version) => version.id === state.activeVersionId
      );
      targetId = stillExists ? state.activeVersionId : versions[0].id;
    }
    await selectVersion(targetId);
  }

  async function selectVersion(versionId) {
    if (!versionId) {
      return;
    }
    state.activeVersionId = versionId;
    state.page = 1;
    resetFilters(false);

    const version = state.versions.find((item) => item.id === versionId);
    if (version) {
      els.versionTitle.textContent = formatVersion(version.version_key);
      els.versionMeta.textContent =
        `${config().label} · ${version.source_filename} · ` +
        `上传于 ${version.uploaded_at} · 共 ${version.total_rows} 条记录`;
    }

    renderVersions();
    setControlsEnabled(true);
    await reloadCurrent();
  }

  async function reloadCurrent() {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    if (!versionId) {
      return;
    }

    viewSeq += 1;
    const seq = viewSeq;
    setLoading(true);

    try {
      const summary = await api(
        `${config().apiBase}/versions/${versionId}/summary`
      );
      if (
        seq !== viewSeq ||
        moduleKey !== state.module ||
        versionId !== state.activeVersionId
      ) {
        return;
      }
      state.summary = summary;
      renderSummary(summary);
      renderFilterOptions(summary);
      updateHeader(summary);
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    } finally {
      if (seq === viewSeq) {
        setLoading(false);
      }
    }
  }

  // ---------- summary / filters ----------

  function renderSummary(summary) {
    const cards = config().summaryCards(summary);
    els.summaryCards.replaceChildren(
      ...cards.map((card) => {
        const element = document.createElement("div");
        element.className = `summary-card ${card.tone || ""}`.trim();

        const label = document.createElement("span");
        label.className = "summary-label";
        label.textContent = card.label;

        const value = document.createElement("strong");
        value.className = "summary-value";
        value.textContent = String(card.value);

        const hint = document.createElement("span");
        hint.className = "summary-hint";
        hint.textContent = card.hint;

        element.append(label, value, hint);
        return element;
      })
    );

    const reasons = summary.reason_counts || [];
    if (!reasons.length) {
      els.reasonBar.classList.add("hidden");
      els.reasonBar.replaceChildren();
      return;
    }

    els.reasonBar.replaceChildren();
    const label = document.createElement("span");
    label.className = "reason-label";
    label.textContent = "异常类型";
    els.reasonBar.append(label);

    for (const item of reasons) {
      const chip = document.createElement("span");
      chip.className = "reason-chip";
      chip.textContent = `${item.reason} × ${item.count}`;
      els.reasonBar.append(chip);
    }
    els.reasonBar.classList.remove("hidden");
  }

  function renderFilterOptions(summary) {
    els.filterGroup.replaceChildren();

    for (const filter of config().filters) {
      const select = document.createElement("select");
      select.dataset.filterKey = filter.key;
      select.setAttribute("aria-label", filter.label);

      if (filter.options) {
        for (const option of filter.options) {
          const element = document.createElement("option");
          element.value = option.value;
          element.textContent = option.label;
          select.append(element);
        }
      } else {
        const defaultOption = document.createElement("option");
        defaultOption.value = "";
        defaultOption.textContent = filter.label;
        select.append(defaultOption);

        const items = summary?.[filter.optionKey] || [];
        for (const item of items) {
          const option = document.createElement("option");
          option.value = item.name;
          option.textContent = item.name;
          select.append(option);
        }
      }

      const desired = state.filters[filter.key];
      if (
        desired !== undefined &&
        Array.from(select.options).some((option) => option.value === desired)
      ) {
        select.value = desired;
      }

      select.addEventListener("change", () => {
        state.filters[filter.key] = select.value;
        state.page = 1;
        refreshRecordsOnly();
      });
      els.filterGroup.append(select);
    }
  }

  function resetFilters(refresh = true) {
    state.filters = defaultFilters();
    state.page = 1;
    els.searchInput.value = "";
    els.filterGroup.querySelectorAll("select").forEach((select) => {
      const key = select.dataset.filterKey;
      const value = state.filters[key];
      if (Array.from(select.options).some((option) => option.value === value)) {
        select.value = value;
      }
    });
    if (refresh) {
      refreshRecordsOnly();
    }
  }

  // ---------- records / table ----------

  async function loadRecords(seq) {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    const payload = {
      search: state.filters.search,
      sort: state.sort.field,
      order: state.sort.order,
      page: state.page,
      page_size: state.pageSize,
    };
    for (const filter of config().filters) {
      payload[filter.key] = state.filters[filter.key] ?? "";
    }

    const data = await api(config().queryEndpoint(versionId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (
      seq !== viewSeq ||
      moduleKey !== state.module ||
      versionId !== state.activeVersionId
    ) {
      return null;
    }

    if (data.total > 0 && (state.page - 1) * state.pageSize >= data.total) {
      state.page = Math.max(1, Math.ceil(data.total / state.pageSize));
      return loadRecords(seq);
    }

    state.total = data.total;
    renderTable(data.items);
    renderPagination();
    return data;
  }

  function renderTable(items) {
    els.tableBody.replaceChildren();
    refreshSortMarks();

    if (!items.length) {
      setTableEmpty(
        true,
        "没有匹配的记录",
        "请调整搜索关键词或筛选条件后重试"
      );
      return;
    }

    setTableEmpty(false);
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      fragment.append(renderRow(item));
    }
    els.tableBody.append(fragment);
  }

  function renderRow(item) {
    const tr = document.createElement("tr");
    if (item.review_status === "待审核") {
      tr.classList.add("row-anomaly");
    }
    tr.tabIndex = 0;
    tr.setAttribute("aria-label", "查看记录详情");

    for (const column of config().columns) {
      const td = document.createElement("td");
      if (column.className) {
        td.className = column.className;
      }

      if (column.type === "status") {
        td.append(makeBadge(item));
      } else if (column.type === "chip") {
        const chip = document.createElement("span");
        chip.className = "class-chip";
        chip.textContent = column.format
          ? column.format(item[column.key], item)
          : formatText(item[column.key]);
        td.append(chip);
      } else if (column.type === "delta") {
        const value = item[column.key];
        const span = document.createElement("span");
        span.textContent = column.format
          ? column.format(value, item)
          : formatText(value);
        const numeric = Number(value);
        if (item.is_new && column.key === "delta") {
          span.className = "delta-new";
        } else if (value === null || value === undefined) {
          span.className = "delta-flat";
        } else if (numeric > 0) {
          span.className = "delta-up";
        } else if (numeric < 0) {
          span.className = "delta-down";
        } else {
          span.className = "delta-flat";
        }
        td.append(span);
      } else {
        const raw = item[column.key];
        td.textContent = column.format
          ? column.format(raw, item)
          : raw === null || raw === undefined || raw === ""
            ? "—"
            : String(raw);
      }
      tr.append(td);
    }

    tr.addEventListener("click", () => openDrawer(item));
    tr.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        openDrawer(item);
      }
    });

    return tr;
  }

  function renderPagination() {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.total === 0) {
      els.pageInfo.textContent = "共 0 条";
    } else {
      els.pageInfo.textContent =
        `共 ${state.total} 条 · 第 ${state.page} / ${totalPages} 页`;
    }
    els.prevPage.disabled = state.page <= 1 || state.total === 0;
    els.nextPage.disabled =
      state.total === 0 || state.page >= totalPages;
  }

  async function refreshRecordsOnly() {
    viewSeq += 1;
    const seq = viewSeq;
    setLoading(true);
    try {
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    } finally {
      if (seq === viewSeq) {
        setLoading(false);
      }
    }
  }

  // ---------- drawer / review ----------

  function detailItem(label, value, options = {}) {
    const wrapper = document.createElement("div");
    wrapper.className = `detail-item${options.wide ? " wide" : ""}`;

    const labelElement = document.createElement("div");
    labelElement.className = "detail-label";
    labelElement.textContent = label;

    const valueElement = document.createElement("div");
    valueElement.className = `detail-value${
      options.mono ? " mono" : ""
    }`.trim();
    valueElement.textContent = value;

    wrapper.append(labelElement, valueElement);
    return wrapper;
  }

  function buildHistoryBox(code) {
    const box = document.createElement("div");
    box.className = "history-box";

    const title = document.createElement("div");
    title.className = "history-title";
    title.textContent = "历史库存趋势";

    const body = document.createElement("div");
    body.className = "history-body";
    body.textContent = "正在加载历史版本…";

    const caption = document.createElement("div");
    caption.className = "history-caption";

    box.append(title, body, caption);

    api(`${config().apiBase}/history?code=${encodeURIComponent(code)}`)
      .then((points) => renderHistory(body, caption, points || []))
      .catch(() => {
        body.textContent = "历史数据加载失败";
      });

    return box;
  }

  function renderHistory(body, caption, points) {
    const series = points.filter(
      (point) => point.qty !== null && point.qty !== undefined
    );
    body.replaceChildren();
    caption.textContent = "";

    if (series.length < 2) {
      body.textContent = "暂无可对比的历史版本（至少需要 2 个版本）";
      return;
    }

    const width = 460;
    const height = 78;
    const padX = 10;
    const padY = 12;
    const values = series.map((point) => Number(point.qty));
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;

    const coords = values.map((value, index) => {
      const x = padX + (index * (width - padX * 2)) / (series.length - 1);
      const y =
        height - padY - ((value - min) / span) * (height - padY * 2);
      return [x, y];
    });

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("class", "sparkline");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      `库存从 ${formatQty(values[0])} 箱变化到 ` +
        `${formatQty(values[values.length - 1])} 箱`
    );

    const polyline = document.createElementNS(svgNS, "polyline");
    polyline.setAttribute(
      "points",
      coords.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")
    );
    polyline.setAttribute("fill", "none");
    polyline.setAttribute("stroke", "#2563eb");
    polyline.setAttribute("stroke-width", "2");
    polyline.setAttribute("stroke-linejoin", "round");
    polyline.setAttribute("stroke-linecap", "round");
    svg.append(polyline);

    coords.forEach(([x, y], index) => {
      const circle = document.createElementNS(svgNS, "circle");
      circle.setAttribute("cx", x.toFixed(1));
      circle.setAttribute("cy", y.toFixed(1));
      circle.setAttribute("r", index === coords.length - 1 ? "3.2" : "2.2");
      circle.setAttribute(
        "fill",
        index === coords.length - 1 ? "#1d4ed8" : "#93c5fd"
      );
      const pointTitle = document.createElementNS(svgNS, "title");
      pointTitle.textContent =
        `${series[index].version_key}：${formatQty(values[index])} 箱`;
      circle.append(pointTitle);
      svg.append(circle);
    });

    body.append(svg);

    const first = series[0];
    const last = series[series.length - 1];
    caption.textContent =
      `${first.version_key} ${formatQty(values[0])} 箱 → ` +
      `${last.version_key} ${formatQty(values[values.length - 1])} 箱 · ` +
      `共 ${series.length} 个版本 · 最低 ${formatQty(min)} / ` +
      `最高 ${formatQty(max)}`;
  }

  function openDrawer(item) {
    els.drawerTitle.textContent = config().titleOf(item);
    els.drawerSubtitle.textContent = config().subtitleOf(item);

    els.drawerBody.replaceChildren();

    const grid = document.createElement("div");
    grid.className = "detail-grid";
    for (const field of config().detailFields(item)) {
      grid.append(
        detailItem(field.label, field.value, {
          mono: field.mono,
          wide: field.wide,
        })
      );
    }

    const anomalyBox = document.createElement("div");
    anomalyBox.className = "anomaly-box";

    const title = document.createElement("div");
    title.className = "anomaly-title";

    const note = document.createElement("p");
    note.className = "anomaly-note";

    const actions = document.createElement("div");
    actions.className = "drawer-actions";

    if (item.review_status === "待审核") {
      title.textContent = "待审核异常";
      const list = document.createElement("ul");
      list.className = "anomaly-list";
      for (const reason of (item.anomaly_reasons || "").split("；")) {
        if (!reason.trim()) {
          continue;
        }
        const li = document.createElement("li");
        li.textContent = reason.trim();
        list.append(li);
      }
      note.textContent =
        "请核对原始数据；确认该记录无误后，可将其异常标记排除，恢复为正常数据。";

      const clearButton = document.createElement("button");
      clearButton.type = "button";
      clearButton.className = "btn btn-primary";
      clearButton.textContent = "排除异常（确认无误）";
      clearButton.addEventListener("click", () => reviewItem(item, "clear"));

      anomalyBox.append(title, list, note);
      actions.append(clearButton);
    } else if (item.anomaly_cleared) {
      anomalyBox.classList.add("is-clear");
      title.textContent = "数据正常";
      note.textContent =
        "该记录曾标记异常，已由人工审核确认并排除，当前按正常数据展示。";

      const details = document.createElement("details");
      details.className = "audit-details";
      const summary = document.createElement("summary");
      summary.textContent = "查看原始异常原因";
      const list = document.createElement("ul");
      list.className = "anomaly-list";
      for (const reason of (item.anomaly_reasons || "").split("；")) {
        if (!reason.trim()) {
          continue;
        }
        const li = document.createElement("li");
        li.textContent = reason.trim();
        list.append(li);
      }
      details.append(summary, list);

      const restoreButton = document.createElement("button");
      restoreButton.type = "button";
      restoreButton.className = "btn btn-ghost";
      restoreButton.textContent = "恢复异常";
      restoreButton.addEventListener("click", () =>
        reviewItem(item, "restore")
      );

      anomalyBox.append(title, note, details);
      actions.append(restoreButton);
    } else {
      anomalyBox.classList.add("is-clear");
      title.textContent = "数据正常";
      note.textContent = "该记录没有异常标记。";
      anomalyBox.append(title, note);
    }

    if (actions.childElementCount > 0) {
      anomalyBox.append(actions);
    }

    els.drawerBody.append(grid);
    if (config().history && item.code) {
      els.drawerBody.append(buildHistoryBox(item.code));
    }
    els.drawerBody.append(anomalyBox);
    els.drawerOverlay.classList.remove("hidden");
    els.drawerClose.focus();
  }

  function closeDrawer() {
    els.drawerOverlay.classList.add("hidden");
    els.drawerBody.replaceChildren();
  }

  async function reviewItem(item, action) {
    setLoading(true);
    try {
      await api(config().reviewEndpoint(item.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      });
      toast(
        action === "clear"
          ? "已排除异常，该记录已恢复为正常数据"
          : "已恢复异常标记",
        "success"
      );
      closeDrawer();
      await refreshAfterReview();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  async function refreshAfterReview() {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    if (!versionId) {
      return;
    }
    viewSeq += 1;
    const seq = viewSeq;

    try {
      const [summary, versions] = await Promise.all([
        api(`${config().apiBase}/versions/${versionId}/summary`),
        api(`${config().apiBase}/versions`),
      ]);
      if (
        seq !== viewSeq ||
        moduleKey !== state.module ||
        versionId !== state.activeVersionId
      ) {
        return;
      }
      state.summary = summary;
      state.versions = versions;
      renderSummary(summary);
      renderVersions();
      renderFilterOptions(summary);
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    }
  }

  // ---------- delete ----------

  function askDeleteVersion(version) {
    deleteTarget = version;
    els.confirmText.textContent =
      `将删除 ${formatVersion(version.version_key)} 版本的` +
      `全部 ${version.total_rows} 条${config().label}数据，删除后无法恢复。`;
    els.confirmOverlay.classList.remove("hidden");
    els.confirmDelete.focus();
  }

  function closeConfirm() {
    els.confirmOverlay.classList.add("hidden");
    deleteTarget = null;
  }

  async function confirmDeleteVersion() {
    if (!deleteTarget) {
      return;
    }
    const target = deleteTarget;
    setLoading(true);
    try {
      await api(`${config().apiBase}/versions/${target.id}`, {
        method: "DELETE",
      });
      closeConfirm();
      toast("数据版本已删除", "success");
      if (state.activeVersionId === target.id) {
        state.activeVersionId = null;
      }
      await loadVersions();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  // ---------- upload ----------

  function todayValue() {
    const now = new Date();
    const year = now.getFullYear();
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function openDateModal(file) {
    pendingUploadFile = file;
    els.dateInput.value = todayValue();
    els.dateOverlay.classList.remove("hidden");
    els.dateConfirm.focus();
  }

  function closeDateModal() {
    els.dateOverlay.classList.add("hidden");
    pendingUploadFile = null;
  }

  function confirmDateUpload() {
    const file = pendingUploadFile;
    const date = els.dateInput.value;
    if (!file) {
      closeDateModal();
      return;
    }
    if (!date) {
      toast("请选择本次库存版本日期", "error", 4000);
      return;
    }
    closeDateModal();
    doUpload(file, date);
  }

  function handleFileSelected(file) {
    if (!file) {
      return;
    }
    if (!/\.xlsx$/i.test(file.name)) {
      toast("仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式", "error", 6000);
      return;
    }
    if (config().needsDate) {
      openDateModal(file);
      return;
    }
    doUpload(file);
  }

  async function doUpload(file, snapshotDate) {
    const moduleKey = state.module;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file, file.name);
    if (snapshotDate) {
      formData.append("snapshot_date", snapshotDate);
    }

    try {
      const version = await api(config().uploadEndpoint, {
        method: "POST",
        body: formData,
      });
      if (moduleKey !== state.module) {
        return;
      }
      const pending = version.pending_rows;
      toast(
        `导入成功：${version.total_rows} 条记录` +
          (pending ? `，其中 ${pending} 条待审核` : "，全部校验通过"),
        "success",
        5200
      );
      state.activeVersionId = version.id;
      await loadVersions(version.id);
    } catch (error) {
      toast(error.message, "error", 8000);
    } finally {
      setUploading(false);
      els.fileInput.value = "";
    }
  }

  // ---------- events ----------

  function bindEvents() {
    for (const button of els.moduleButtons) {
      button.addEventListener("click", () => {
        if (uploading) {
          return;
        }
        activateModule(button.dataset.module);
      });
    }

    els.uploadTrigger.addEventListener("click", () => {
      els.fileInput.click();
    });

    els.fileInput.addEventListener("change", () => {
      const file = els.fileInput.files?.[0];
      els.fileInput.value = "";
      handleFileSelected(file);
    });

    for (const eventName of ["dragenter", "dragover"]) {
      els.uploadTrigger.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        els.uploadTrigger.classList.add("is-dragover");
      });
    }

    for (const eventName of ["dragleave", "drop"]) {
      els.uploadTrigger.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        els.uploadTrigger.classList.remove("is-dragover");
      });
    }

    els.uploadTrigger.addEventListener("drop", (event) => {
      handleFileSelected(event.dataTransfer?.files?.[0]);
    });

    window.addEventListener("dragover", (event) => event.preventDefault());
    window.addEventListener("drop", (event) => event.preventDefault());

    let searchTimerId = null;
    els.searchInput.addEventListener("input", () => {
      if (searchTimerId) {
        clearTimeout(searchTimerId);
      }
      searchTimerId = setTimeout(() => {
        state.filters.search = els.searchInput.value.trim();
        state.page = 1;
        refreshRecordsOnly();
      }, 260);
    });

    els.resetFilters.addEventListener("click", () => resetFilters(true));

    els.prevPage.addEventListener("click", () => {
      if (state.page > 1) {
        state.page -= 1;
        refreshRecordsOnly();
      }
    });

    els.nextPage.addEventListener("click", () => {
      if (state.page * state.pageSize < state.total) {
        state.page += 1;
        refreshRecordsOnly();
      }
    });

    els.exportBtn.addEventListener("click", () => {
      if (!state.activeVersionId) {
        return;
      }
      window.location.href = config().exportEndpoint(state.activeVersionId);
      toast("正在生成 Excel 文件…", "success", 2600);
    });

    els.drawerClose.addEventListener("click", closeDrawer);
    els.drawerOverlay.addEventListener("click", (event) => {
      if (event.target === els.drawerOverlay) {
        closeDrawer();
      }
    });

    els.confirmCancel.addEventListener("click", closeConfirm);
    els.confirmOverlay.addEventListener("click", (event) => {
      if (event.target === els.confirmOverlay) {
        closeConfirm();
      }
    });
    els.confirmDelete.addEventListener("click", confirmDeleteVersion);

    els.dateCancel.addEventListener("click", closeDateModal);
    els.dateOverlay.addEventListener("click", (event) => {
      if (event.target === els.dateOverlay) {
        closeDateModal();
      }
    });
    els.dateConfirm.addEventListener("click", confirmDateUpload);

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") {
        return;
      }
      if (!els.dateOverlay.classList.contains("hidden")) {
        closeDateModal();
      } else if (!els.confirmOverlay.classList.contains("hidden")) {
        closeConfirm();
      } else if (!els.drawerOverlay.classList.contains("hidden")) {
        closeDrawer();
      }
    });
  }

  async function init() {
    state.filters = defaultFilters();
    bindEvents();
    updateModuleUI();
    renderTableHead();
    renderFilterOptions(null);
    clearView();
    await loadVersions();
  }

  init();
})();
