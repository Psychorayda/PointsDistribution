(() => {
  "use strict";

  const PAGE_SIZE = 50;

  const STATUS_OPTIONS = [
    { value: "all", label: "全部状态" },
    { value: "normal", label: "正常" },
    { value: "pending", label: "待审核异常" },
    { value: "cleared", label: "已排除异常" },
  ];

  const STATUS_FILTER_OPTIONS = [
    { value: "normal", label: "正常" },
    { value: "pending", label: "待审核" },
    { value: "cleared", label: "已排除异常" },
  ];

  const STATUS_FILTER_OPTIONS_WITH_MISSING = [
    ...STATUS_FILTER_OPTIONS,
    { value: "missing", label: "缺失" },
  ];

  const TAG_OPTIONS = [
    { value: "培育", label: "培育" },
    { value: "激励", label: "激励" },
    { value: "异常", label: "异常" },
    { value: "无", label: "无" },
  ];

  const formatPrice = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number) ? String(value) : number.toFixed(2);
  };

  const formatSignedPrice = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    return `${number > 0 ? "+" : ""}${number.toFixed(2)}`;
  };

  const PRICE_RELATION_OPTIONS = [
    { value: "all", label: "全部价格关系" },
    { value: "inversion", label: "倒挂（流通<批发）" },
    { value: "premium", label: "溢价（流通>批发）" },
    { value: "flat", label: "持平（流通=批发）" },
    { value: "unknown", label: "未知" },
    { value: "retail_below", label: "零售低于批发" },
  ];

  const formatPoints = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN", { useGrouping: false });
  };

  const formatQty = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN", {
          maximumFractionDigits: 6,
          useGrouping: false,
        });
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
      number.toLocaleString("zh-CN", {
        maximumFractionDigits: 6,
        useGrouping: false,
      })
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

  const formatRatio = (part, total) => {
    const numerator = Number(part);
    const denominator = Number(total);
    if (
      !Number.isFinite(numerator) ||
      !Number.isFinite(denominator) ||
      denominator <= 0
    ) {
      return "—";
    }
    return formatShare((numerator / denominator) * 100);
  };

  const INVENTORY_CARTONS_PER_BOX = 250;

  const inventoryUnitLabel = () =>
    state.module === "inventory" && state.inventoryUnit === "carton"
      ? "条"
      : "箱";

  const toInventoryDisplay = (value) => {
    if (value === null || value === undefined || value === "") {
      return null;
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return null;
    }
    return (
      number *
      (state.module === "inventory" && state.inventoryUnit === "carton"
        ? INVENTORY_CARTONS_PER_BOX
        : 1)
    );
  };

  const formatInventoryQty = (value) => {
    const converted = toInventoryDisplay(value);
    return converted === null ? "—" : formatQty(converted);
  };

  const formatInventorySignedQty = (value) => {
    const converted = toInventoryDisplay(value);
    return converted === null ? "—" : formatSignedQty(converted);
  };

  const formatInventoryTotal = (value) => {
    const converted = toInventoryDisplay(value);
    if (converted === null) {
      return "—";
    }
    return converted.toLocaleString("zh-CN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      useGrouping: false,
    });
  };

  const formatInventorySignedTotal = (value) => {
    const converted = toInventoryDisplay(value);
    if (converted === null) {
      return "—";
    }
    const sign = converted > 0 ? "+" : "";
    return (
      sign +
      converted.toLocaleString("zh-CN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
        useGrouping: false,
      })
    );
  };

  const formatText = (value) =>
    value === null || value === undefined || value === ""
      ? "—"
      : String(value);

  const canonicalValue = (value) => {
    if (value === null || value === undefined) {
      return "";
    }
    if (typeof value === "boolean") {
      return value ? "true" : "false";
    }
    if (typeof value === "number" && Number.isInteger(value)) {
      return String(value);
    }
    return String(value).trim();
  };

  const FLAG_FILTER_OPTIONS = [
    { value: "true", label: "是" },
    { value: "false", label: "否" },
  ];

  const CLASS_STATE_FILTER_OPTIONS = [
    { value: "natural_nurture", label: "自然培育" },
    { value: "natural_incentive", label: "自然激励" },
    { value: "manual_nurture", label: "人工培育" },
    { value: "manual_incentive", label: "人工激励" },
    { value: "natural_compat", label: "自然兼容" },
    { value: "conflict", label: "沿用冲突" },
  ];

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
      searchPlaceholder: "搜索编码、内码、名称、品牌或条码",
      uploadTitle: "上传商品数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个商品管理导出文件",
      minWidth: 1380,
      defaultSort: { field: "row_no", order: "asc" },
      batchReviewEndpoint: (versionId) =>
        `/api/versions/${versionId}/products/batch-review`,
      batchDeleteEndpoint: (versionId) =>
        `/api/versions/${versionId}/products/delete-records`,
      exportIdsEndpoint: (versionId, ids) =>
        `/api/versions/${versionId}/export?ids=${ids.join(",")}`,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "manufacturer",
          label: "厂家",
          kind: "combo",
          optionField: "manufacturer",
          valueField: "manufacturer",
          dependsOn: [],
        },
        {
          key: "price_class",
          label: "价类",
          kind: "combo",
          optionField: "price_class",
          valueField: "price_class",
          dependsOn: ["manufacturer"],
        },
        { key: "tags", label: "标签", kind: "static", options: TAG_OPTIONS },
        {
          key: "status",
          label: "状态",
          kind: "static",
          options: STATUS_FILTER_OPTIONS,
        },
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
          key: "inner_code",
          label: "商品内码",
          sort: "inner_code",
          className: "col-inner-code mono",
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
          filterKey: "manufacturer",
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
          filterKey: "price_class",
          format: formatText,
        },
        {
          key: "tag",
          label: "标签",
          sort: "tag",
          className: "col-tag",
          type: "tag",
          filterKey: "tags",
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          type: "status",
          filterKey: "status",
        },
      ],
      summaryCards: (summary) => {
        const total = Number(summary.total_rows || 0);
        const pending = Number(summary.pending_rows || 0);
        const tagCounts = new Map(
          (summary.tags || []).map((item) => [item.name, Number(item.count || 0)])
        );
        const nurture = tagCounts.get("培育") || 0;
        const incentive = tagCounts.get("激励") || 0;
        return [
          {
            label: "总商品数",
            value: total,
            tone: "",
            hint: "当前版本全部商品",
          },
          {
            label: "待审核异常",
            value: pending,
            tone: "red",
            hint: `占比 ${formatRatio(pending, total)}`,
          },
          {
            label: "培育商品数",
            value: nurture,
            tone: "blue",
            hint: `占比 ${formatRatio(nurture, total)}`,
          },
          {
            label: "激励商品数",
            value: incentive,
            tone: "green",
            hint: `占比 ${formatRatio(incentive, total)}`,
          },
        ];
      },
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
        { label: "标签", value: formatText(item.tag) },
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
      searchPlaceholder: "搜索客户编码、名称或客户经理",
      uploadTitle: "上传客户积分",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个客户积分查询导出文件",
      minWidth: 1488,
      defaultSort: { field: "row_no", order: "asc" },
      batchReviewEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/records/batch-review`,
      batchDeleteEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/records/delete`,
      exportIdsEndpoint: (versionId, ids) =>
        `/api/customer/versions/${versionId}/export?ids=${ids.join(",")}`,
      titleOf: (item) => item.customer_name || "未命名客户",
      subtitleOf: (item) =>
        `客户编码 ${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "tier_text",
          label: "档位",
          kind: "combo",
          optionField: "tier_text",
          valueField: "tier_text",
          dependsOn: [],
        },
        {
          key: "point_tiers",
          label: "积分档位",
          kind: "ranges",
          dependsOn: [],
        },
        {
          key: "status",
          label: "状态",
          kind: "static",
          options: STATUS_FILTER_OPTIONS,
        },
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
          filterKey: "tier_text",
          format: formatText,
        },
        {
          key: "point_tier",
          label: "积分档位",
          sort: "point_tier",
          width: 92,
          type: "chip",
          filterKey: "point_tiers",
          format: (value) => (value ? `第${value}档` : "—"),
        },
        {
          key: "point_range_label",
          label: "积分区间",
          sort: "point_range_label",
          width: 118,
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
          filterKey: "status",
        },
      ],
      summaryCards: (summary) => {
        const total = Number(summary.total_rows || 0);
        const pending = Number(summary.pending_rows || 0);
        const creditCustomers = Number(summary.credit_customer_count || 0);
        const archiveTotal = Number(summary.archive_total_rows || 0);
        return [
          {
            label: "积分客户数",
            value: creditCustomers,
            tone: "",
            hint: `占比客户档案当前版本总客户数 ${formatRatio(
              creditCustomers,
              archiveTotal
            )}`,
          },
          {
            label: "待审核异常",
            value: pending,
            tone: "red",
            hint: `占比 ${formatRatio(pending, total)}`,
          },
          {
            label: "累计获得积分",
            value: formatPoints(summary.earned_points_total),
            tone: "blue",
            hint: "全部客户累计获得积分合计",
          },
          {
            label: "当前可用积分",
            value: formatPoints(summary.available_points_total),
            tone: "green",
            hint: "全部客户当前可用积分合计",
          },
        ];
      },
      detailFields: (item) => [
        {
          label: "客户编码",
          value: formatText(item.customer_code),
          mono: true,
        },
        { label: "档位", value: formatText(item.tier_text) },
        { label: "客户名称", value: formatText(item.customer_name), wide: true },
        { label: "市场部", value: formatText(item.market_dept) },
        { label: "客户经理", value: formatText(item.manager_name) },
        { label: "累计获得积分", value: formatPoints(item.earned_points) },
        { label: "累计使用积分", value: formatPoints(item.used_points) },
        { label: "累计过期积分", value: formatPoints(item.expired_points) },
        { label: "当前可用积分", value: formatPoints(item.available_points) },
        { label: "即将过期积分", value: formatPoints(item.expiring_points) },
        {
          label: "积分档位",
          value: item.point_tier ? `第${item.point_tier}档` : "—",
        },
        { label: "积分区间", value: formatText(item.point_range_label) },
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
      minWidth: 2720,
      defaultSort: { field: "row_no", order: "asc" },
      batchReviewEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/records/batch-review`,
      batchDeleteEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/records/delete`,
      exportIdsEndpoint: (versionId, ids) =>
        `/api/archive/versions/${versionId}/export?ids=${ids.join(",")}`,
      titleOf: (item) =>
        item.customer_name || item.license_no || "未命名客户",
      subtitleOf: (item) =>
        `许可证号 ${item.license_no || "—"} · 客户编码 ` +
        `${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "market_dept",
          label: "市场部",
          kind: "combo",
          optionField: "market_dept",
          valueField: "market_dept",
          dependsOn: [],
        },
        {
          key: "terminal_category",
          label: "终端类别",
          kind: "combo",
          optionField: "terminal_category",
          valueField: "terminal_category",
          dependsOn: ["market_dept"],
        },
        {
          key: "business_type",
          label: "经营业态",
          kind: "combo",
          optionField: "business_type",
          valueField: "business_type",
          dependsOn: ["market_dept"],
        },
        {
          key: "business_district",
          label: "商圈类型",
          kind: "combo",
          optionField: "business_district",
          valueField: "business_district",
          dependsOn: ["market_dept"],
        },
        {
          key: "status",
          label: "状态",
          kind: "static",
          options: STATUS_FILTER_OPTIONS,
        },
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
          filterKey: "terminal_category",
          format: formatText,
        },
        {
          key: "business_type",
          label: "经营业态",
          sort: "business_type",
          width: 96,
          filterKey: "business_type",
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
          filterKey: "market_dept",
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
          filterKey: "business_district",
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
          filterKey: "status",
        },
      ],
      summaryCards: (summary) => {
        const total = Number(summary.total_rows || 0);
        const pending = Number(summary.pending_rows || 0);
        const cloudPos = Number(summary.cloud_pos_count || 0);
        const nationalPoint = Number(
          summary.national_collection_point_count || 0
        );
        return [
          {
            label: "总客户数",
            value: total,
            tone: "",
            hint: "当前版本全部客户",
          },
          {
            label: "待审核异常",
            value: pending,
            tone: "red",
            hint: `占比 ${formatRatio(pending, total)}`,
          },
          {
            label: "国采点客户数",
            value: nationalPoint,
            tone: "blue",
            hint: `占比 ${formatRatio(nationalPoint, total)}`,
          },
          {
            label: "云POS客户数",
            value: cloudPos,
            tone: "green",
            hint: `占比 ${formatRatio(cloudPos, total)}`,
          },
        ];
      },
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
        `/api/inventory/versions/${versionId}/export?unit=${state.inventoryUnit}`,
      searchPlaceholder: "搜索卷烟编码或名称",
      uploadTitle: "上传库存数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      uploadNote: "上传后需选择本次库存版本日期",
      emptyText: "请先上传一个库存查询导出文件",
      needsDate: true,
      history: true,
      minWidth: 1200,
      defaultSort: { field: "row_no", order: "asc" },
      batchReviewEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/records/batch-review`,
      batchDeleteEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/records/delete`,
      exportIdsEndpoint: (versionId, ids) =>
        `/api/inventory/versions/${versionId}/export?ids=${ids.join(",")}`,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "status",
          label: "状态",
          kind: "static",
          options: STATUS_FILTER_OPTIONS_WITH_MISSING,
        },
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
          label: () => `总可用数（${inventoryUnitLabel()}）`,
          sort: "qty",
          className: "num",
          width: 140,
          format: formatInventoryQty,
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
          label: () => `上期库存（${inventoryUnitLabel()}）`,
          sort: "prev_qty",
          className: "num",
          width: 118,
          format: formatInventoryQty,
        },
        {
          key: "delta",
          label: () => `变化量（${inventoryUnitLabel()}）`,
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
            return formatInventorySignedQty(value);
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
          filterKey: "status",
        },
      ],
      summaryCards: (summary) => {
        const hasPrev = Boolean(summary.prev_version_key);
        const delta = summary.delta_total;
        const totalRows = Number(summary.product_total || summary.total_rows || 0);
        const pending = Number(summary.pending_rows || 0);
        const inStock = Number(summary.in_stock_count || 0);
        const unit = inventoryUnitLabel();
        return [
          {
            label: `总库存（${unit}）`,
            value: formatInventoryTotal(summary.total_qty),
            tone: "blue",
            hint: "全部 SKU 可用库存合计",
          },
          {
            label: "待审核异常",
            value: pending,
            tone: "red",
            hint: `占比 ${formatRatio(pending, totalRows)}`,
          },
          {
            label: "有库存商品数量",
            value: inStock,
            tone: "",
            hint: `占比 ${formatRatio(inStock, totalRows)}`,
          },
          {
            label: "较上期变化",
            value: hasPrev ? formatInventorySignedTotal(delta) : "—",
            tone: !hasPrev
              ? "gray"
              : delta > 0
                ? "red"
                : delta < 0
                  ? "green"
                  : "gray",
            hint: hasPrev
              ? `较 ${formatVersion(summary.prev_version_key)} ${formatDeltaPct(summary.delta_total_pct)}`
              : "暂无上期版本",
          },
        ];
      },
      detailFields: (item) => [
        { label: "卷烟编码", value: formatText(item.code), mono: true },
        {
          label: `总可用数（${inventoryUnitLabel()}）`,
          value: formatInventoryQty(item.qty),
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
          label: `上期库存（${inventoryUnitLabel()}）`,
          value: item.has_prev
            ? item.is_new
              ? "上期无"
              : formatInventoryQty(item.prev_qty)
            : "暂无上期版本",
        },
        {
          label: `变化量（${inventoryUnitLabel()}）`,
          value: item.is_new
            ? "新增"
            : item.has_prev
              ? formatInventorySignedQty(item.delta)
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
    price: {
      key: "price",
      label: "采集价格",
      apiBase: "/api/price",
      uploadEndpoint: "/api/price/upload",
      inspectEndpoint: "/api/price/inspect",
      queryEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/price/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/export`,
      searchPlaceholder: "搜索卷烟名称、条码或工业企业",
      uploadTitle: "上传价格数据",
      uploadHint: "点击选择或拖入 .xls / .xlsx 文件",
      uploadNote: "校验通过后需确认价格归属月份",
      emptyText: "请先上传一个价格采集导出文件",
      fileExtensions: [".xls", ".xlsx"],
      needsMonth: true,
      history: true,
      historyKind: "price",
      minWidth: 1600,
      defaultSort: { field: "row_no", order: "asc" },
      batchReviewEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/records/batch-review`,
      batchDeleteEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/records/delete`,
      exportIdsEndpoint: (versionId, ids) =>
        `/api/price/versions/${versionId}/export?ids=${ids.join(",")}`,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `条码 ${item.barcode || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "manufacturer",
          label: "工业企业",
          kind: "combo",
          optionField: "manufacturer",
          valueField: "manufacturer",
          dependsOn: [],
        },
        {
          key: "price_class",
          label: "价类",
          kind: "combo",
          optionField: "price_class",
          valueField: "price_class",
          dependsOn: ["manufacturer"],
        },
        {
          key: "relation",
          label: "价格关系",
          kind: "static",
          options: [
            { value: "inversion", label: "倒挂（流通<批发）" },
            { value: "premium", label: "溢价（流通>批发）" },
            { value: "flat", label: "持平（流通=批发）" },
            { value: "unknown", label: "未知" },
            { value: "retail_below", label: "零售低于批发" },
          ],
        },
        {
          key: "status",
          label: "状态",
          kind: "static",
          options: STATUS_FILTER_OPTIONS_WITH_MISSING,
        },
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
          key: "manufacturer",
          label: "工业企业",
          sort: "manufacturer",
          width: 120,
          filterKey: "manufacturer",
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "name-cell",
          width: 240,
          format: formatText,
        },
        {
          key: "barcode",
          label: "卷烟条码",
          sort: "barcode",
          className: "mono",
          width: 140,
          format: formatText,
        },
        {
          key: "price_class",
          label: "价类细分",
          sort: "price_class",
          width: 92,
          type: "chip",
          filterKey: "price_class",
          format: formatText,
        },
        {
          key: "wholesale_price",
          label: "批发价",
          sort: "wholesale_price",
          className: "num",
          width: 92,
          format: formatPrice,
        },
        {
          key: "suggested_retail_price",
          label: "建议零售价",
          sort: "suggested_retail_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "market_retail_price",
          label: "当月零售价",
          sort: "market_retail_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "market_circulation_price",
          label: "当月流通价",
          sort: "market_circulation_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "retail_wholesale_diff",
          label: "批零价差",
          sort: "retail_wholesale_diff",
          className: "num",
          width: 96,
          type: "price-delta",
          format: formatSignedPrice,
        },
        {
          key: "circulation_wholesale_diff",
          label: "流通价差",
          sort: "circulation_wholesale_diff",
          className: "num",
          width: 96,
          type: "price-delta",
          format: formatSignedPrice,
        },
        {
          key: "price_relation",
          label: "价格关系",
          sort: "price_relation",
          width: 88,
          type: "relation",
          filterKey: "relation",
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
          filterKey: "status",
        },
      ],
      summaryCards: (summary) => {
        const total = Number(summary.total_rows || 0);
        const missing = Number(summary.missing_count || 0);
        const inversion = Number(summary.inversion_count || 0);
        const premium = Number(summary.premium_count || 0);
        return [
          {
            label: "总商品数",
            value: total,
            tone: "",
            hint: "当前版本全部商品",
          },
          {
            label: "缺失价格商品",
            value: missing,
            tone: "red",
            hint: `占比 ${formatRatio(missing, total)}`,
          },
          {
            label: "倒挂商品数",
            value: inversion,
            tone: "red",
            hint: `占比 ${formatRatio(inversion, total)}`,
          },
          {
            label: "溢价商品数",
            value: premium,
            tone: "green",
            hint: `占比 ${formatRatio(premium, total)}`,
          },
        ];
      },
      detailFields: (item) => [
        { label: "工业企业", value: formatText(item.manufacturer) },
        { label: "卷烟条码", value: formatText(item.barcode), mono: true },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        { label: "价类细分", value: formatText(item.price_class) },
        { label: "高端烟", value: formatText(item.is_high_end) },
        { label: "高价位烟", value: formatText(item.is_high_price) },
        {
          label: "批发价（元/条）",
          value: formatPrice(item.wholesale_price),
        },
        {
          label: "建议零售价（元/条）",
          value: formatPrice(item.suggested_retail_price),
        },
        {
          label: "当月零售价（元/条）",
          value: formatPrice(item.market_retail_price),
        },
        {
          label: "当月流通价（元/条）",
          value: formatPrice(item.market_circulation_price),
        },
        {
          label: "批零价差（零售-批发）",
          value: formatSignedPrice(item.retail_wholesale_diff),
        },
        {
          label: "流通价差（流通-批发）",
          value: formatSignedPrice(item.circulation_wholesale_diff),
        },
        {
          label: "流通溢价率",
          value: formatDeltaPct(item.circulation_wholesale_pct),
        },
        {
          label: "零售对建议价偏差",
          value: formatSignedPrice(item.retail_suggested_diff),
        },
        { label: "价格关系", value: formatText(item.price_relation) },
        { label: "零售执行", value: formatText(item.retail_relation) },
      ],
    },
    points: {
      key: "points",
      label: "商品积分",
      apiBase: "/api/product-points",
      uploadEndpoint: "",
      queryEndpoint: () => "",
      exportEndpoint: (versionId) =>
        `/api/product-points/versions/${versionId}/export`,
      searchPlaceholder: "搜索商品名称、条码或生产厂商",
      uploadTitle: "商品积分由价格数据自动生成",
      uploadHint: "价格上传后自动联动生成，无需单独上传",
      uploadNote: "价格数据更新后自动生成大版本",
      emptyText: "请先在采集价格模块上传价格数据",
      minWidth: 1480,
      columns: [],
      filters: [],
      summaryCards: () => [],
      detailFields: () => [],
    },
  };

  const ADD_RECORD_CONFIGS = {
    product: {
      title: "新增商品信息",
      subtitle: "填写商品详细信息，保存后新增到当前商品信息版本。",
      endpoint: (versionId) => `/api/versions/${versionId}/products/add`,
      fields: [
        { key: "code", label: "卷烟编码", required: true },
        { key: "inner_code", label: "商品内码" },
        { key: "name", label: "卷烟名称", required: true },
        { key: "manufacturer", label: "厂家简称" },
        { key: "brand", label: "品牌名称" },
        { key: "price_class", label: "卷烟价类" },
        { key: "pack_barcode", label: "包条形码" },
        { key: "carton_barcode", label: "条条形码" },
        { key: "transfer_price", label: "工商调拨价", type: "number" },
        { key: "wholesale_price", label: "统一批发价", type: "number" },
        { key: "retail_price", label: "建议零售价", type: "number" },
      ],
    },
    archive: {
      title: "新增客户档案",
      subtitle: "填写客户档案详细信息，保存后新增到当前客户档案版本。",
      endpoint: (versionId) =>
        `/api/archive/versions/${versionId}/records/add`,
      fields: [
        { key: "license_no", label: "许可证号" },
        { key: "customer_name", label: "客户名称", required: true },
        { key: "customer_code", label: "客户编码" },
        { key: "tier_text", label: "客户分档" },
        { key: "tier_value", label: "分档数值", type: "number" },
        { key: "order_cycle", label: "订货周期" },
        { key: "order_week", label: "订货周次" },
        { key: "terminal_level", label: "终端层级大类" },
        { key: "terminal_category", label: "终端类别" },
        { key: "business_type", label: "经营业态" },
        { key: "market_type", label: "市场类型" },
        { key: "market_subtype", label: "市场类型细分" },
        { key: "market_dept", label: "市场部" },
        { key: "business_status", label: "经营状态" },
        { key: "is_cloud_pos", label: "是否云POS户" },
        { key: "business_district", label: "商圈类型" },
        { key: "national_market_type", label: "(国)市场类型" },
        { key: "national_urban_rural_code", label: "(国)城乡分类代码" },
        { key: "national_business_type", label: "(国)业态类型" },
        { key: "national_business_subtype", label: "(国标)业态细分" },
        { key: "national_business_district", label: "(国)商圈类型" },
        { key: "is_national_collection_point", label: "是否国家局信息采集点" },
        { key: "gis_lng", label: "GIS经度" },
        { key: "gis_lat", label: "GIS纬度" },
      ],
    },
    price: {
      title: "新增采集价格",
      subtitle: "填写商品价格信息，保存后新增到当前采集价格版本。",
      endpoint: (versionId) =>
        `/api/price/versions/${versionId}/records/add`,
      fields: [
        { key: "manufacturer", label: "工业企业", required: true },
        { key: "name", label: "卷烟名称", required: true },
        { key: "barcode", label: "卷烟条码", required: true },
        { key: "price_class", label: "价类细分" },
        { key: "is_high_end", label: "高端烟" },
        { key: "is_high_price", label: "高价位烟" },
        { key: "wholesale_price", label: "批发价", type: "number" },
        { key: "suggested_retail_price", label: "建议零售价", type: "number" },
        { key: "market_retail_price", label: "当月零售价", type: "number" },
        { key: "market_circulation_price", label: "当月流通价", type: "number" },
      ],
    },
    customer: {
      title: "新增客户积分",
      subtitle: "填写客户积分信息，保存后新增到当前客户积分版本。",
      endpoint: (versionId) =>
        `/api/customer/versions/${versionId}/records/add`,
      fields: [
        { key: "customer_code", label: "客户编码", required: true },
        { key: "customer_name", label: "客户名称", required: true },
        { key: "district", label: "所属区县" },
        { key: "market_dept", label: "市场部" },
        { key: "manager_name", label: "客户经理" },
        { key: "tier_text", label: "档位" },
        { key: "tier_value", label: "档位数值", type: "number" },
        { key: "business_type", label: "经营业态" },
        { key: "earned_points", label: "累计获得积分", type: "number" },
        { key: "used_points", label: "累计使用积分", type: "number" },
        { key: "expired_points", label: "累计过期积分", type: "number" },
        { key: "available_points", label: "当前可用积分", type: "number" },
        { key: "expiring_points", label: "即将过期积分", type: "number" },
      ],
    },
    inventory: {
      title: "新增库存数据",
      subtitle: "填写商品库存信息，保存后新增到当前库存版本。",
      endpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/records/add`,
      fields: [
        { key: "code", label: "卷烟编码", required: true },
        { key: "name", label: "卷烟名称", required: true },
        { key: "qty", label: "总可用数（箱）", type: "number" },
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
    selection: new Set(),
    inventoryUnit: "box",
  };

  const settingsState = {
    active: false,
    loaded: false,
    saving: false,
    section: "calendar",
    current: null,
    versions: [],
    monthCycles: [],
    startCycleId: "",
    today: "",
    defaultPlanDate: "",
    draft: [],
    error: "",
  };

  const calendarState = {
    year: 0,
    month: 0,
    data: null,
    selectedId: null,
    editingCycle: null,
    loading: false,
  };

  const filterState = {
    open: false,
    key: "",
    module: "",
    tab: "",
    anchor: null,
    temp: new Set(),
    options: [],
    total: 0,
    remote: false,
    seq: 0,
  };

  const pointsState = {
    versions: [],
    activeVersionId: null,
    detail: null,
    entries: [],
    filtered: [],
    page: 1,
    pageSize: PAGE_SIZE,
    filters: { search: "" },
    sort: { field: "manual", order: "asc" },
    selection: new Set(),
    readOnly: false,
    mode: "draft",
    currentSmallVersion: null,
    viewingSmallVersion: false,
    dirty: false,
    saving: false,
    tab: "nurture",
    cycleId: null,
    weekCycles: [],
    showAll: false,
    autoTop: true,
    incentiveEnabledBarcodes: new Set(),
    conflicts: new Map(),
    pendingPrevious: new Map(),
    highlightBarcode: "",
  };

  const incentiveState = {
    detail: null,
    periods: [],
    period: null,
    entries: [],
    filtered: [],
    page: 1,
    pageSize: PAGE_SIZE,
    filters: { search: "" },
    sort: { field: "manual", order: "asc" },
    selection: new Set(),
    readOnly: true,
    dirty: false,
    saving: false,
    showAll: false,
    autoTop: true,
    cycleId: null,
    nurtureEnabledBarcodes: new Set(),
    conflicts: new Map(),
    pendingPrevious: new Map(),
    highlightBarcode: "",
  };

  const estimateState = {
    context: null, cycles: [], cycleId: null, scenarios: [], detail: null,
    result: null, dirty: false, saving: false, creating: false, calculating: false,
    calcTimer: null, calcSeq: 0, contextSeq: 0, undoStack: [],
    activeTab: "products", expandedTiers: new Set(),
    collapsedPanels: {},
    selectedPreset: "custom",
    customers: {
      search: "", tierSeq: "", district: "", status: "all", sort: "available_points",
      order: "desc", page: 1, pageSize: 50, data: null, loading: false,
      searchTimer: null, seq: 0,
    },
    preset: null, presetLoading: false,
  };

  const formulaState = {
    loaded: false,
    saving: false,
    schemes: [],
    activeId: null,
    selectedId: null,
    draft: null,
    history: [],
    metadata: null,
    error: "",
    activeField: "nurture_loss_formula",
  };

  let viewSeq = 0;
  let confirmAction = null;
  let classStatusModalState = null;
  let toastTimer = null;
  let filterSearchTimer = null;
  let uploading = false;
  let pendingUploadFile = null;
  let pendingPriceFile = null;
  let centerSeq = 0;

  const centerState = {
    overview: null,
    tree: null,
    monthId: null,
    weekId: null,
    weekCycles: [],
    loading: false,
  };

  const wizardState = {
    dataset: null,
    file: null,
    cycleId: null,
    check: null,
  };

  const CENTER_DATASETS = {
    product: {
      label: "商品信息",
      level: "month",
      module: "product",
      uploadable: true,
    },
    archive: {
      label: "客户档案",
      level: "month",
      module: "archive",
      uploadable: true,
    },
    price: {
      label: "采集价格",
      level: "month",
      module: "price",
      uploadable: true,
    },
    product_point: {
      label: "商品积分",
      level: "month",
      module: "points",
      uploadable: false,
      autoNote: "上传采集价格后自动生成",
    },
    inventory: {
      label: "商品库存",
      level: "week",
      module: "inventory",
      uploadable: true,
      deps: [{ label: "商品信息", gate: "hard" }],
    },
    customer: {
      label: "客户积分",
      level: "week",
      module: "customer",
      uploadable: true,
      deps: [
        { label: "客户档案", gate: "hard" },
        { label: "积分区间", gate: "soft" },
      ],
    },
    product_point_small: {
      label: "商品积分小版本",
      level: "week",
      module: "points",
      uploadable: false,
      autoNote: "在商品积分页面保存本期后生成",
    },
  };

  const CENTER_UPLOAD = {
    product: { url: "/api/upload", accept: ".xlsx" },
    archive: { url: "/api/archive/upload", accept: ".xlsx" },
    price: { url: "/api/price/upload", accept: ".xls,.xlsx" },
    inventory: { url: "/api/inventory/upload", accept: ".xlsx" },
    customer: { url: "/api/customer/upload", accept: ".xlsx" },
  };

  const CENTER_STATUS = {
    ready: { label: "已就绪", className: "is-ready" },
    anomaly: { label: "有异常", className: "is-anomaly" },
    missing: { label: "未上传", className: "is-missing" },
  };

  const $ = (id) => document.getElementById(id);
  const els = {
    sidebarToggle: $("sidebarToggle"),
    navBack: $("navBack"),
    breadcrumb: $("breadcrumb"),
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
    resetFilters: $("resetFilters"),
    inventoryUnitSwitch: $("inventoryUnitSwitch"),
    inventoryUnitButtons: Array.from(
      document.querySelectorAll("[data-inventory-unit]")
    ),
    batchBar: $("batchBar"),
    batchSelectionInfo: $("batchSelectionInfo"),
    batchSelectAll: $("batchSelectAll"),
    batchClearReview: $("batchClearReview"),
    batchRestoreReview: $("batchRestoreReview"),
    batchExport: $("batchExport"),
    batchDelete: $("batchDelete"),
    batchClear: $("batchClear"),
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
    pageSizeSelect: $("pageSizeSelect"),
    pageJumpInput: $("pageJumpInput"),
    pageJumpGo: $("pageJumpGo"),
    dataToolbar: $("dataToolbar"),
    versionSection: $("versionSection"),
    settingsButton: $("settingsButton"),
    settingsView: $("settingsView"),
    pointRangeBody: $("pointRangeBody"),
    pointRangeSave: $("pointRangeSave"),
    pointRangeReset: $("pointRangeReset"),
    pointRangeAdd: $("pointRangeAdd"),
    pointRangeNewValue: $("pointRangeNewValue"),
    pointRangeCurrent: $("pointRangeCurrent"),
    pointRangeStatus: $("pointRangeStatus"),
    pointRangeError: $("pointRangeError"),
    pointRangeStartCycle: $("pointRangeStartCycle"),
    pointRangeStartHint: $("pointRangeStartHint"),
    pointRangeOverlay: $("pointRangeOverlay"),
    pointRangeDialogTitle: $("pointRangeDialogTitle"),
    pointRangeDialogText: $("pointRangeDialogText"),
    pointRangeDialogCycle: $("pointRangeDialogCycle"),
    pointRangeDialogHint: $("pointRangeDialogHint"),
    pointRangeDialogCancel: $("pointRangeDialogCancel"),
    pointRangeDialogConfirm: $("pointRangeDialogConfirm"),
    pointRangeHistory: $("pointRangeHistory"),
    pointRangeHistoryCount: $("pointRangeHistoryCount"),
    pointFormulaPane: $("pointFormulaPane"),
    formulaNew: $("formulaNew"),
    formulaDuplicate: $("formulaDuplicate"),
    formulaActivate: $("formulaActivate"),
    formulaDelete: $("formulaDelete"),
    formulaSave: $("formulaSave"),
    formulaCurrent: $("formulaCurrent"),
    formulaStatus: $("formulaStatus"),
    formulaSchemeList: $("formulaSchemeList"),
    formulaName: $("formulaName"),
    formulaRevision: $("formulaRevision"),
    formulaMarginRate: $("formulaMarginRate"),
    formulaConsumptionRate: $("formulaConsumptionRate"),
    formulaPriceClassPoints: $("formulaPriceClassPoints"),
    formulaSections: $("formulaSections"),
    formulaError: $("formulaError"),
    formulaHistory: $("formulaHistory"),
    formulaHistoryCount: $("formulaHistoryCount"),
    loadingOverlay: $("loadingOverlay"),
    drawerOverlay: $("drawerOverlay"),
    drawerTitle: $("drawerTitle"),
    drawerSubtitle: $("drawerSubtitle"),
    drawerBody: $("drawerBody"),
    drawerClose: $("drawerClose"),
    confirmOverlay: $("confirmOverlay"),
    confirmTitle: $("confirmTitle"),
    confirmText: $("confirmText"),
    confirmCancel: $("confirmCancel"),
    confirmDelete: $("confirmDelete"),
    dateOverlay: $("dateOverlay"),
    dateInput: $("dateInput"),
    dateCancel: $("dateCancel"),
    dateConfirm: $("dateConfirm"),
    monthOverlay: $("monthOverlay"),
    monthText: $("monthText"),
    monthSummary: $("monthSummary"),
    monthInput: $("monthInput"),
    monthWarnings: $("monthWarnings"),
    monthCancel: $("monthCancel"),
    monthConfirm: $("monthConfirm"),
    toast: $("toast"),
    moduleButtons: Array.from(document.querySelectorAll(".module-btn")),
    uploadTitle: document.querySelector("#uploadTrigger .upload-title"),
    uploadHint: document.querySelector("#uploadTrigger .upload-hint"),
    uploadNote: document.querySelector("#uploadTrigger .upload-note"),
    pointsView: $("pointsView"),
    pointsSummary: $("pointsSummary"),
    pointsSearch: $("pointsSearch"),
    pointsShowAll: $("pointsShowAll"),
    pointsResetFilters: $("pointsResetFilters"),
    pointsSave: $("pointsSave"),
    pointsBatchBar: $("pointsBatchBar"),
    pointsSelectionInfo: $("pointsSelectionInfo"),
    pointsSelectAll: $("pointsSelectAll"),
    pointsBatchEnable: $("pointsBatchEnable"),
    pointsBatchDisable: $("pointsBatchDisable"),
    pointsBatchManual: $("pointsBatchManual"),
    pointsBatchClass: $("pointsBatchClass"),
    pointsBatchClear: $("pointsBatchClear"),
    pointsNotice: $("pointsNotice"),
    pointsTable: $("pointsTable"),
    pointsHeadRow: $("pointsHeadRow"),
    pointsBody: $("pointsBody"),
    pointsEmpty: $("pointsEmpty"),
    pointsEmptyTitle: $("pointsEmptyTitle"),
    pointsEmptyText: $("pointsEmptyText"),
    pointsPageInfo: $("pointsPageInfo"),
    pointsPrevPage: $("pointsPrevPage"),
    pointsNextPage: $("pointsNextPage"),
    pointsPageSize: $("pointsPageSize"),
    pointsPageJump: $("pointsPageJump"),
    pointsPageJumpGo: $("pointsPageJumpGo"),
    pointsHistoryList: $("pointsHistoryList"),
    pointsHistoryCount: $("pointsHistoryCount"),
    pointsBackToDraft: $("pointsBackToDraft"),
    pointsTabs: $("pointsTabs"),
    pointsTabNurture: $("pointsTabNurture"),
    pointsTabIncentive: $("pointsTabIncentive"),
    nurturePointsPane: $("nurturePointsPane"),
    incentivePointsPane: $("incentivePointsPane"),
    incentiveSummary: $("incentiveSummary"),
    incentiveSearch: $("incentiveSearch"),
    incentiveShowAll: $("incentiveShowAll"),
    incentiveResetFilters: $("incentiveResetFilters"),
    incentiveRetry: $("incentiveRetry"),
    incentiveSave: $("incentiveSave"),
    incentiveBatchBar: $("incentiveBatchBar"),
    incentiveSelectionInfo: $("incentiveSelectionInfo"),
    incentiveSelectAll: $("incentiveSelectAll"),
    incentiveBatchEnable: $("incentiveBatchEnable"),
    incentiveBatchDisable: $("incentiveBatchDisable"),
    incentiveBatchManual: $("incentiveBatchManual"),
    incentiveBatchLock: $("incentiveBatchLock"),
    incentiveBatchClear: $("incentiveBatchClear"),
    incentiveNotice: $("incentiveNotice"),
    incentiveTable: $("incentiveTable"),
    incentiveHeadRow: $("incentiveHeadRow"),
    incentiveBody: $("incentiveBody"),
    incentiveEmpty: $("incentiveEmpty"),
    incentiveEmptyTitle: $("incentiveEmptyTitle"),
    incentiveEmptyText: $("incentiveEmptyText"),
    incentivePageInfo: $("incentivePageInfo"),
    incentivePrevPage: $("incentivePrevPage"),
    incentiveNextPage: $("incentiveNextPage"),
    incentivePageSize: $("incentivePageSize"),
    incentivePageJump: $("incentivePageJump"),
    incentivePageJumpGo: $("incentivePageJumpGo"),
    incentiveHistoryList: $("incentiveHistoryList"),
    incentiveHistoryCount: $("incentiveHistoryCount"),
    incentiveBackToCurrent: $("incentiveBackToCurrent"),
    centerView: $("centerView"),
    centerMonthSelect: $("centerMonthSelect"),
    centerWeekSelect: $("centerWeekSelect"),
    centerCompletion: $("centerCompletion"),
    centerNext: $("centerNext"),
    centerPipeline: $("centerPipeline"),
    centerTimeline: $("centerTimeline"),
    centerTree: $("centerTree"),
    cycleOverlay: $("cycleOverlay"),
    cycleTitle: $("cycleTitle"),
    cycleText: $("cycleText"),
    cycleLevel: $("cycleLevel"),
    cycleId: $("cycleId"),
    cycleMonthField: $("cycleMonthField"),
    cycleMonth: $("cycleMonth"),
    cycleParentField: $("cycleParentField"),
    cycleParent: $("cycleParent"),
    cycleStartField: $("cycleStartField"),
    cycleEndField: $("cycleEndField"),
    cycleStart: $("cycleStart"),
    cycleEnd: $("cycleEnd"),
    cycleLabel: $("cycleLabel"),
    cycleDescription: $("cycleDescription"),
    cycleRemark: $("cycleRemark"),
    cyclePointRangeField: $("cyclePointRangeField"),
    cyclePointRange: $("cyclePointRange"),
    cycleDelete: $("cycleDelete"),
    cycleError: $("cycleError"),
    cycleCancel: $("cycleCancel"),
    cycleConfirm: $("cycleConfirm"),
    settingsNavItems: Array.from(
      document.querySelectorAll("[data-settings-section]")
    ),
    calendarPane: $("calendarPane"),
    pointRangePane: $("pointRangePane"),
    calendarPrev: $("calendarPrev"),
    calendarNext: $("calendarNext"),
    calendarToday: $("calendarToday"),
    calendarTitle: $("calendarTitle"),
    calendarGrid: $("calendarGrid"),
    calendarWeekLegend: $("calendarWeekLegend"),
    calendarNewMonth: $("calendarNewMonth"),
    calendarNewWeek: $("calendarNewWeek"),
    filterPopover: $("filterPopover"),
    filterPopoverTitle: $("filterPopoverTitle"),
    filterPopoverClose: $("filterPopoverClose"),
    filterPopoverSearch: $("filterPopoverSearch"),
    filterPopoverOptions: $("filterPopoverOptions"),
    filterPopoverClear: $("filterPopoverClear"),
    filterPopoverApply: $("filterPopoverApply"),
    wizardOverlay: $("wizardOverlay"),
    wizardTitle: $("wizardTitle"),
    wizardSubtitle: $("wizardSubtitle"),
    wizardMonth: $("wizardMonth"),
    wizardWeekField: $("wizardWeekField"),
    wizardWeek: $("wizardWeek"),
    wizardDeps: $("wizardDeps"),
    wizardExtra: $("wizardExtra"),
    wizardFile: $("wizardFile"),
    wizardFileName: $("wizardFileName"),
    wizardFileHint: $("wizardFileHint"),
    wizardError: $("wizardError"),
    wizardCancel: $("wizardCancel"),
    wizardConfirm: $("wizardConfirm"),
    pointsCycleSelect: $("pointsCycleSelect"),
    pointsAutoTop: $("pointsAutoTop"),
    pointsPrevPlan: $("pointsPrevPlan"),
    incentiveAutoTop: $("incentiveAutoTop"),
    incentivePrevPlan: $("incentivePrevPlan"),
    incentiveCycleSelect: $("incentiveCycleSelect"),
    addRecordBtn: $("addRecordBtn"),
    recordOverlay: $("recordOverlay"),
    recordTitle: $("recordTitle"),
    recordSubtitle: $("recordSubtitle"),
    recordFields: $("recordFields"),
    recordError: $("recordError"),
    recordCancel: $("recordCancel"),
    recordConfirm: $("recordConfirm"),
    estimateView: $("estimateView"),
    estimateCycleSelect: $("estimateCycleSelect"),
    estimateNameInput: $("estimateNameInput"),
    estimateScenarioSelect: $("estimateScenarioSelect"),
    estimateSourceChips: $("estimateSourceChips"),
    estimateNew: $("estimateNew"),
    estimateDuplicate: $("estimateDuplicate"),
    estimateSave: $("estimateSave"),
    estimateConfirm: $("estimateConfirm"),
    estimateRefreshSource: $("estimateRefreshSource"),
    estimateSyncPriority: $("estimateSyncPriority"),
    estimateDelete: $("estimateDelete"),
    estimateExport: $("estimateExport"),
    estimateDirtyBadge: $("estimateDirtyBadge"),
    estimateStatusBadge: $("estimateStatusBadge"),
    estimateSummary: $("estimateSummary"),
    estimateEmpty: $("estimateEmpty"),
    estimateBody: $("estimateBody"),
    estimateProducts: $("estimateProducts"),
    estimateMatrixWrap: $("estimateMatrixWrap"),
    estimateCalcState: $("estimateCalcState"),
    estimateUndo: $("estimateUndo"),
    estimateClearCaps: $("estimateClearCaps"),
    estimatePresetOptions: $("estimatePresetOptions"),
    estimatePresetSelectedName: $("estimatePresetSelectedName"),
    estimatePresetPreview: $("estimatePresetPreview"),
    estimateNotice: $("estimateNotice"),
    estimateTabContent: $("estimateTabContent"),
    estimateTabs: Array.from(document.querySelectorAll("[data-estimate-tab]")),
    estimateClearColumns: $("estimateClearColumns"),
    estimateColumnsOverlay: $("estimateColumnsOverlay"),
    estimateColumnsList: $("estimateColumnsList"),
    estimateColumnsAll: $("estimateColumnsAll"),
    estimateColumnsCancel: $("estimateColumnsCancel"),
    estimateColumnsConfirm: $("estimateColumnsConfirm"),
    estimateExportOverlay: $("estimateExportOverlay"),
    estimateExportAll: $("estimateExportAll"),
    estimateExportList: $("estimateExportList"),
    estimateExportCancel: $("estimateExportCancel"),
    estimateExportConfirm: $("estimateExportConfirm"),
    estimateStandardExportSection: $("estimateStandardExportSection"),
    estimateTemplateExportSection: $("estimateTemplateExportSection"),
    estimateTemplateSummary: $("estimateTemplateSummary"),
    estimateTemplateWarning: $("estimateTemplateWarning"),
    pointsExportOverlay: $("pointsExportOverlay"),
    pointsTemplateExportSection: $("pointsTemplateExportSection"),
    pointsExportCardCode: $("pointsExportCardCode"),
    pointsExportCardName: $("pointsExportCardName"),
    pointsTemplateSummary: $("pointsTemplateSummary"),
    pointsTemplateWarning: $("pointsTemplateWarning"),
    pointsExportCancel: $("pointsExportCancel"),
    pointsExportConfirm: $("pointsExportConfirm"),
    importInnerCodesBtn: $("importInnerCodesBtn"),
    importInnerCodesInput: $("importInnerCodesInput"),
    estimatePanels: Array.from(document.querySelectorAll("[data-estimate-panel]")),
    estimatePanelToggles: Array.from(document.querySelectorAll("[data-estimate-collapse]")),
    classStatusOverlay: $("classStatusOverlay"),
    classStatusTitle: $("classStatusTitle"),
    classStatusSubtitle: $("classStatusSubtitle"),
    classStatusNotice: $("classStatusNotice"),
    classStatusOptions: $("classStatusOptions"),
    classStatusCancel: $("classStatusCancel"),
    classStatusConfirm: $("classStatusConfirm"),
    estimatePresetOverlay: $("estimatePresetOverlay"),
    estimatePresetTitle: $("estimatePresetTitle"),
    estimatePresetDesc: $("estimatePresetDesc"),
    estimatePresetSummary: $("estimatePresetSummary"),
    estimatePresetChanges: $("estimatePresetChanges"),
    estimatePresetCancel: $("estimatePresetCancel"),
    estimatePresetApply: $("estimatePresetApply"),
  };

  const TRASH_ICON = `
    <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
      <path d="M4 7h16M9 7V5h6v2M7 7l1 12h8l1-12M10 11v5M14 11v5"
            fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;

  const SIDEBAR_STORAGE_KEY = "pdm.sidebarCollapsed";
  const NAV_MODULE_LABELS = {
    center: "版本中心",
    product: "商品信息",
    archive: "客户档案",
    price: "采集价格",
    inventory: "商品库存",
    customer: "客户积分",
    points: "商品积分",
    estimate: "积分测算",
    settings: "系统设置",
  };
  const NAV_SETTINGS_LABELS = {
    calendar: "访销日历",
    "point-range": "积分区间",
    "point-formula": "积分公式",
  };
  const NAV_POINTS_TAB_LABELS = {
    nurture: "培育商品积分",
    incentive: "激励商品积分",
  };
  const navState = { history: [], suppress: false, ready: false };

  function currentNavView() {
    if (settingsState.active) {
      return {
        key: `settings:${settingsState.section}`,
        module: "settings",
        section: settingsState.section,
      };
    }
    if (state.module === "points") {
      return {
        key: `points:${pointsState.tab}`,
        module: "points",
        tab: pointsState.tab,
      };
    }
    if (state.module === "estimate") {
      return { key: "estimate", module: "estimate" };
    }
    if (state.module === "center") {
      return { key: "center", module: "center" };
    }
    return { key: state.module, module: state.module };
  }

  function parentNavView(view) {
    if (!view) {
      return null;
    }
    if (view.module === "settings") {
      if (view.section && view.section !== "calendar") {
        return {
          key: "settings:calendar",
          module: "settings",
          section: "calendar",
        };
      }
      return { key: "center", module: "center" };
    }
    if (view.module === "points" && view.tab === "incentive") {
      return {
        key: "points:nurture",
        module: "points",
        tab: "nurture",
      };
    }
    if (view.module === "center") {
      return null;
    }
    return { key: "center", module: "center" };
  }

  function pushNavHistory(targetView = null) {
    if (!navState.ready || navState.suppress) {
      return;
    }
    const current = currentNavView();
    if (targetView && current.key === targetView.key) {
      return;
    }
    const last = navState.history[navState.history.length - 1];
    if (!last || last.key !== current.key) {
      navState.history.push({ ...current });
      if (navState.history.length > 50) {
        navState.history.shift();
      }
    }
  }

  function renderNavTrail() {
    if (!els.breadcrumb || !els.navBack) {
      return;
    }
    const view = currentNavView();
    const items = [];
    if (view.module === "center") {
      items.push({ label: "版本中心", current: true });
    } else {
      items.push({
        label: "版本中心",
        view: { key: "center", module: "center" },
      });
      if (view.module === "settings") {
        items.push({
          label: "系统设置",
          view: {
            key: "settings:calendar",
            module: "settings",
            section: "calendar",
          },
        });
        items.push({
          label: NAV_SETTINGS_LABELS[view.section] || "设置",
          current: true,
        });
      } else if (view.module === "points") {
        items.push({
          label: "商品积分",
          view: { key: "points:nurture", module: "points", tab: "nurture" },
        });
        items.push({
          label: NAV_POINTS_TAB_LABELS[view.tab] || "商品积分",
          current: true,
        });
      } else {
        items.push({
          label: NAV_MODULE_LABELS[view.module] || "数据管理",
          current: true,
        });
      }
    }

    els.breadcrumb.replaceChildren();
    items.forEach((item, index) => {
      if (index > 0) {
        const sep = document.createElement("span");
        sep.className = "breadcrumb-sep";
        sep.textContent = "/";
        els.breadcrumb.append(sep);
      }
      if (item.current || !item.view) {
        const span = document.createElement("span");
        span.className = "breadcrumb-item is-current";
        span.setAttribute("aria-current", "page");
        span.textContent = item.label;
        els.breadcrumb.append(span);
        return;
      }
      const button = document.createElement("button");
      button.type = "button";
      button.className = "breadcrumb-item breadcrumb-link";
      button.textContent = item.label;
      button.addEventListener("click", () => {
        guardNavigation(() => navigateToView(item.view));
      });
      els.breadcrumb.append(button);
    });

    const canBack = Boolean(
      navState.history.length || parentNavView(view)
    );
    els.navBack.disabled = !canBack;
  }

  async function applyNavView(view) {
    if (!view) {
      return;
    }
    if (view.module === "settings") {
      if (settingsState.active) {
        switchSettingsSection(view.section || "calendar");
      } else {
        enterSettings(view.section || "calendar");
      }
      return;
    }
    if (view.module === "points") {
      if (state.module !== "points" || !state.initialized) {
        await activateModule("points");
      } else if (settingsState.active) {
        exitSettings();
      }
      if (view.tab && pointsState.tab !== view.tab) {
        await switchPointsTab(view.tab, { force: true });
      }
      return;
    }
    await activateModule(view.module || "center");
  }

  async function navigateToView(view) {
    if (!view) {
      return;
    }
    const previous = navState.suppress;
    navState.suppress = true;
    try {
      await applyNavView(view);
    } finally {
      navState.suppress = previous;
      renderNavTrail();
    }
  }

  function discardSettingsDrafts() {
    if (formulaState.draft) {
      const selected = formulaState.schemes.find(
        (scheme) => scheme.id === formulaState.selectedId
      );
      if (selected) {
        formulaState.draft = cloneFormulaScheme(selected);
        formulaState.baseline = formulaComparable(formulaState.draft);
      }
    }
    if (settingsState.current && settingsState.draft) {
      settingsState.draft = settingsState.current.boundaries.slice();
    }
    if (els.pointRangeBody) {
      renderPointRangeTable();
      updatePointRangeState();
    }
  }

  function guardNavigation(action) {
    if (settingsState.active && settingsHasUnsavedChanges()) {
      openConfirm({
        title: "放弃未保存的修改？",
        text: "当前系统设置存在未保存的修改，继续操作将丢失这些修改。",
        confirmLabel: "放弃修改",
        danger: true,
        action: () => {
          discardSettingsDrafts();
          action();
        },
      });
      return;
    }
    if (pointsHasUnsavedChanges()) {
      openConfirm({
        title: "放弃未保存的修改？",
        text: "当前商品积分有未保存的修改，继续操作将丢失这些修改。",
        confirmLabel: "放弃修改",
        danger: true,
        action,
      });
      return;
    }
    if (estimateHasUnsavedChanges()) {
      openConfirm({
        title: "放弃未保存的修改？",
        text: "当前积分测算方案有未保存的修改，继续操作将丢失这些修改。",
        confirmLabel: "放弃修改",
        danger: true,
        action,
      });
      return;
    }
    action();
  }

  function navigateBack() {
    const target = navState.history.length
      ? navState.history[navState.history.length - 1]
      : parentNavView(currentNavView());
    if (!target) {
      return;
    }
    guardNavigation(() => {
      if (navState.history.length) {
        navState.history.pop();
      }
      return navigateToView(target);
    });
  }

  function applySidebarCollapsed(collapsed) {
    const app = document.querySelector(".app");
    if (!app || !els.sidebarToggle) {
      return;
    }
    app.classList.toggle("is-sidebar-collapsed", collapsed);
    els.sidebarToggle.setAttribute(
      "aria-expanded",
      collapsed ? "false" : "true"
    );
    els.sidebarToggle.setAttribute(
      "aria-label",
      collapsed ? "展开导航栏" : "收起导航栏"
    );
    els.sidebarToggle.title = collapsed ? "展开导航栏" : "收起导航栏";
  }

  function initSidebar() {
    let collapsed = false;
    try {
      collapsed = localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1";
    } catch (error) {
      collapsed = false;
    }
    for (const button of els.moduleButtons) {
      if (!button.title) {
        button.title = button.textContent.trim();
      }
    }
    if (els.uploadTrigger && !els.uploadTrigger.title) {
      els.uploadTrigger.title = "上传数据文件";
    }
    if (els.settingsButton && !els.settingsButton.title) {
      els.settingsButton.title = "系统设置";
    }
    applySidebarCollapsed(collapsed);
  }

  function toggleSidebar() {
    const app = document.querySelector(".app");
    if (!app) {
      return;
    }
    const collapsed = !app.classList.contains("is-sidebar-collapsed");
    applySidebarCollapsed(collapsed);
    try {
      localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? "1" : "0");
    } catch (error) {
      // 忽略本地存储不可用的情况
    }
  }

  function config() {
    return MODULE_CONFIGS[state.module];
  }

  async function api(path, options = {}) {
    const response = await fetch(path, options);
    if (!response.ok) {
      let message = `请求失败（${response.status}）`;
      let detail = null;
      try {
        const data = await response.json();
        detail = data.detail;
        if (typeof data.detail === "string") {
          message = data.detail;
        } else if (data.detail && typeof data.detail === "object") {
          message = data.detail.message || JSON.stringify(data.detail);
        }
      } catch {
        /* 保留默认错误信息 */
      }
      const error = new Error(message);
      error.detail = detail;
      throw error;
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
    if (item.review_status === "缺失") {
      return { label: "缺失", className: "badge-warning" };
    }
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
    els.pageSizeSelect.disabled = !enabled;
    els.pageJumpInput.disabled = !enabled;
    els.pageJumpGo.disabled = !enabled;
    els.tableHeadRow
      .querySelectorAll(".th-label-btn, .sort-btn")
      .forEach((button) => (button.disabled = !enabled));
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
      .querySelectorAll("th[data-sort-field]")
      .forEach((th) => {
        const active = th.dataset.sortField === state.sort.field;
        th.classList.toggle("is-sorted", active);
        th.removeAttribute("aria-sort");
        const button = th.querySelector(".sort-btn");
        if (!button) {
          return;
        }
        if (active) {
          th.setAttribute(
            "aria-sort",
            state.sort.order === "asc" ? "ascending" : "descending"
          );
          button.textContent = state.sort.order === "asc" ? "▲" : "▼";
        } else {
          button.textContent = "⇅";
        }
      });
    refreshFilterMarks();
  }

  function refreshFilterMarks() {
    els.tableHeadRow
      .querySelectorAll("th[data-filter-key]")
      .forEach((th) => {
        const key = th.dataset.filterKey;
        const values = state.filters[key];
        const count = Array.isArray(values) ? values.length : 0;
        th.classList.toggle("is-filtered", count > 0);
        const badge = th.querySelector(".filter-count");
        if (badge) {
          badge.textContent = count ? String(count) : "";
          badge.classList.toggle("hidden", count === 0);
        }
      });
  }

  function moduleFilterDefs() {
    const defs = (config().filters || []).map((item) => ({ ...item }));
    const keys = new Set(defs.map((item) => item.key));
    for (const column of config().columns || []) {
      const key = column.filterKey || column.key;
      if (!key || keys.has(key)) {
        continue;
      }
      const columnLabel =
        typeof column.label === "function"
          ? column.label()
          : column.label;
      defs.push({
        key,
        label: columnLabel,
        kind: "combo",
        optionField: column.key,
        valueField: column.key,
        dependsOn: [],
        auto: true,
      });
      keys.add(key);
    }
    return defs;
  }

  function defaultFilters() {
    const filters = { search: "" };
    for (const filter of moduleFilterDefs()) {
      filters[filter.key] = [];
    }
    return filters;
  }

  // ---------- module / header ----------

  function setUploading(show) {
    uploading = show;
    els.uploadTrigger.classList.toggle("is-uploading", show);
    els.moduleButtons.forEach((button) => (button.disabled = show));
    els.settingsButton.disabled = show;
    if (show) {
      els.uploadTitle.textContent = "正在解析文件…";
      els.uploadHint.textContent = "请稍候，正在清洗并写入本地数据库";
    } else if (state.module === "center") {
      els.uploadTitle.textContent = "上传数据";
      els.uploadHint.textContent = "在下方流水线卡片中选择要上传的数据";
    } else {
      const moduleConfig = MODULE_CONFIGS[state.module];
      els.uploadTitle.textContent = moduleConfig?.uploadTitle || "上传数据";
      els.uploadHint.textContent = moduleConfig?.uploadHint || "在版本中心或对应模块上传数据";
    }
  }

  function updateModuleUI() {
    for (const button of els.moduleButtons) {
      const active = button.dataset.module === state.module;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    }
    if (state.module === "center") {
      els.centerView.classList.remove("hidden");
      els.pointsView.classList.add("hidden");
      els.estimateView.classList.add("hidden");
      els.settingsView.classList.add("hidden");
      els.summaryCards.classList.add("hidden");
      els.reasonBar.classList.add("hidden");
      els.dataToolbar.classList.add("hidden");
      els.tablePanel.classList.add("hidden");
      els.batchBar.classList.add("hidden");
      els.uploadTrigger.classList.add("hidden");
      els.versionSection.classList.add("hidden");
      els.exportBtn.classList.add("hidden");
      els.settingsButton.classList.remove("active");
      els.inventoryUnitSwitch.classList.add("hidden");
      document.title = "版本中心 · 数据管理";
      setUploading(false);
      return;
    }
    if (state.module === "estimate") {
      els.centerView.classList.add("hidden");
      els.pointsView.classList.add("hidden");
      els.settingsView.classList.add("hidden");
      els.estimateView.classList.remove("hidden");
      els.summaryCards.classList.add("hidden");
      els.reasonBar.classList.add("hidden");
      els.dataToolbar.classList.add("hidden");
      els.tablePanel.classList.add("hidden");
      els.batchBar.classList.add("hidden");
      els.uploadTrigger.classList.add("hidden");
      els.versionSection.classList.add("hidden");
      els.exportBtn.classList.add("hidden");
      els.settingsButton.classList.remove("active");
      els.inventoryUnitSwitch.classList.add("hidden");
      document.title = "积分测算 · 数据管理";
      setUploading(false);
      return;
    }
    els.centerView.classList.add("hidden");
    els.estimateView.classList.add("hidden");
    const isPoints = state.module === "points";
    els.inventoryUnitSwitch.classList.toggle(
      "hidden",
      state.module !== "inventory"
    );
    for (const button of els.inventoryUnitButtons) {
      const active = button.dataset.inventoryUnit === state.inventoryUnit;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    }
    els.searchInput.placeholder = config().searchPlaceholder;
    els.fileInput.accept = (
      config().fileExtensions || [".xlsx"]
    ).join(",");
    els.uploadNote.textContent =
      config().uploadNote || "按文件名时间戳自动生成版本";
    els.pointsView.classList.toggle("hidden", !isPoints);
    els.summaryCards.classList.toggle("hidden", isPoints);
    els.dataToolbar.classList.toggle("hidden", isPoints);
    els.tablePanel.classList.toggle("hidden", isPoints);
    els.uploadTrigger.classList.toggle("hidden", isPoints);
    els.batchBar.classList.toggle("hidden", isPoints);
    els.versionSection.classList.remove("hidden");
    els.exportBtn.classList.toggle("hidden", false);
    if (isPoints) {
      els.reasonBar.classList.add("hidden");
    }
    document.title = `${config().label} · 数据管理`;
    setUploading(false);
  }

  function setInventoryUnit(unit) {
    if (unit !== "box" && unit !== "carton") {
      return;
    }
    if (state.inventoryUnit === unit) {
      return;
    }
    state.inventoryUnit = unit;
    for (const button of els.inventoryUnitButtons) {
      const active = button.dataset.inventoryUnit === unit;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    }
    if (state.module !== "inventory") {
      return;
    }
    renderTableHead();
    refreshFilterMarks();
    if (state.summary) {
      renderSummary(state.summary);
    }
    if (state.pageItems && state.pageItems.length) {
      renderTable(state.pageItems);
    }
  }

  function renderTableHead() {
    els.tableHeadRow.replaceChildren();
    els.dataTable.style.minWidth = `${config().minWidth + 46}px`;

    const selectTh = document.createElement("th");
    selectTh.className = "select-col";
    selectTh.setAttribute("aria-label", "全选当前页");
    selectTh.append(buildPageSelectCheckbox());
    els.tableHeadRow.append(selectTh);

    for (const column of config().columns) {
      const th = document.createElement("th");
      if (column.className) {
        th.className = column.className;
      }
      if (column.width) {
        th.style.width = `${column.width}px`;
      }

      const filterKey = column.noFilter
        ? null
        : column.filterKey || column.key;
      const columnLabel =
        typeof column.label === "function"
          ? column.label()
          : column.label;
      const label = document.createElement("button");
      label.type = "button";
      label.className = "th-label th-label-btn";
      label.textContent = columnLabel;
      if (filterKey) {
        th.dataset.filterKey = filterKey;
        label.title = `筛选${columnLabel}`;
        label.setAttribute("aria-label", `筛选${columnLabel}`);
        label.addEventListener("click", (event) => {
          event.stopPropagation();
          openFilterPopover(filterKey, label);
        });
        const badge = document.createElement("span");
        badge.className = "filter-count hidden";
        label.append(badge);
      }
      th.append(label);

      if (column.sort) {
        th.dataset.sortField = column.sort;
        const tools = document.createElement("span");
        tools.className = "th-tools";
        const sortButton = document.createElement("button");
        sortButton.type = "button";
        sortButton.className = "sort-btn";
        sortButton.textContent = "⇅";
        sortButton.title = "点击切换排序";
        sortButton.setAttribute("aria-label", `按${columnLabel}排序`);
        sortButton.addEventListener("click", (event) => {
          event.stopPropagation();
          changeSort(column.sort);
        });
        tools.append(sortButton);
        th.append(tools);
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
    const targetView =
      moduleKey === "center"
        ? { key: "center", module: "center" }
        : moduleKey === "points"
          ? { key: "points:nurture", module: "points", tab: "nurture" }
          : moduleKey === "estimate"
            ? { key: "estimate", module: "estimate" }
            : { key: moduleKey, module: moduleKey };
    pushNavHistory(targetView);
    closeFilterPopover();
    closeCycleModal();
    closeUploadWizard();
    if (settingsState.active) {
      exitSettings();
    }
    if (moduleKey === "center") {
      await activateCenter();
      return;
    }
    if (moduleKey === "points") {
      await activatePointsModule();
      return;
    }
    if (moduleKey === "estimate") {
      await activateEstimateModule();
      return;
    }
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
    state.sort = { ...(config().defaultSort || { field: "row_no", order: "asc" }) };
    state.filters = defaultFilters();
    state.selection.clear();
    viewSeq += 1;

    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();
    updateModuleUI();
    renderTableHead();
    renderVersions();
    renderBatchBar();
    clearView();
    await loadVersions();
    renderNavTrail();
  }

  // ---------- version center ----------

  function formatCenterVersion(key) {
    if (!key) {
      return "—";
    }
    if (/^\d{14}$/.test(key)) {
      return formatVersion(key);
    }
    if (/^\d{4}-\d{2}$/.test(key)) {
      return `${key.slice(0, 4)}年${key.slice(5, 7)}月`;
    }
    return String(key);
  }

  function addDays(value, days) {
    const date = new Date(`${value}T00:00:00`);
    date.setDate(date.getDate() + days);
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  async function activateCenter() {
    pushNavHistory({ key: "center", module: "center" });
    if (settingsState.active) {
      exitSettings();
    }
    state.module = "center";
    state.initialized = true;
    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();
    updateModuleUI();
    els.versionTitle.textContent = "版本中心";
    els.versionMeta.textContent =
      "周期在「系统设置 · 访销日历」中设定 · 这里负责更新数据、显示异常与跳转浏览";
    await loadCenter();
    renderNavTrail();
  }

  async function loadCenter(monthId = centerState.monthId, weekId = centerState.weekId) {
    centerSeq += 1;
    const seq = centerSeq;
    centerState.loading = true;
    try {
      const params = new URLSearchParams();
      if (monthId) {
        params.set("month_cycle_id", monthId);
      }
      if (weekId) {
        params.set("week_cycle_id", weekId);
      }
      const [overview, weekCycles] = await Promise.all([
        api(`/api/version-center/overview?${params.toString()}`),
        api("/api/version-center/cycles?level=week"),
      ]);
      if (seq !== centerSeq || state.module !== "center") {
        return;
      }
      centerState.overview = overview;
      centerState.weekCycles = weekCycles;
      centerState.monthId = overview.month_cycle?.id ?? null;
      centerState.weekId = overview.week_cycle?.id ?? null;
      renderCenter();
      if (centerState.monthId) {
        await loadCenterTree(centerState.monthId);
      } else {
        els.centerTree.replaceChildren();
      }
    } catch (error) {
      if (seq === centerSeq) {
        toast(`无法读取版本中心：${error.message}`, "error", 6000);
      }
    } finally {
      if (seq === centerSeq) {
        centerState.loading = false;
      }
    }
  }

  function renderCenter() {
    const overview = centerState.overview;
    if (!overview) {
      return;
    }
    if (!overview.months.length) {
      els.centerMonthSelect.replaceChildren(
        new Option("暂无月度大版本", "")
      );
      els.centerWeekSelect.replaceChildren(
        new Option("暂无周度小版本", "")
      );
      els.centerCompletion.replaceChildren();
      renderCenterNext([]);
      renderCenterPipeline();
      renderCenterTimeline();
      els.centerTree.replaceChildren(
        emptyCenterHint("还没有月度大版本，点击右上角「新建大版本」开始。")
      );
      return;
    }

    fillCenterSelect(
      els.centerMonthSelect,
      overview.months,
      overview.month_cycle?.id,
      "请选择月度大版本"
    );
    const weeks = overview.weeks || [];
    fillCenterSelect(
      els.centerWeekSelect,
      weeks,
      overview.week_cycle?.id,
      "请选择周度小版本"
    );
    els.centerWeekSelect.disabled = !weeks.length;
    renderCenterCompletion(overview);
    renderCenterNext(overview.next_actions || []);
    renderCenterPipeline();
    renderCenterTimeline();
  }

  function fillCenterSelect(select, items, selectedId, placeholder) {
    select.replaceChildren();
    const empty = new Option(placeholder, "");
    empty.disabled = true;
    select.append(empty);
    for (const item of items) {
      const option = new Option(
        `${item.label}（${item.period_start} ~ ${item.period_end}）`,
        String(item.id)
      );
      select.append(option);
    }
    select.value = selectedId ? String(selectedId) : "";
    if (!select.value && items.length) {
      select.value = String(items[0].id);
    }
  }

  function renderCenterCompletion(overview) {
    els.centerCompletion.replaceChildren(
      completionPill("月度基线", overview.month_completion),
      completionPill("本周数据", overview.week_completion)
    );
  }

  function completionPill(label, completion) {
    const pill = document.createElement("span");
    pill.className = "completion-pill";
    const ring = document.createElement("span");
    ring.className = "completion-ring";
    ring.textContent = `${completion.percent}%`;
    ring.style.background =
      completion.percent >= 100
        ? "#12b76a"
        : completion.percent >= 50
          ? "#f79009"
          : "#2563eb";
    const text = document.createElement("span");
    text.innerHTML = `${label} <strong>${completion.ready + completion.anomaly}/${completion.total}</strong>`;
    if (completion.anomaly) {
      text.innerHTML += ` · 异常 ${completion.anomaly}`;
    }
    pill.append(ring, text);
    return pill;
  }

  function renderCenterNext(actions) {
    const head = document.createElement("div");
    head.className = "center-next-head";
    const title = document.createElement("h3");
    title.textContent = "现在该做什么";
    const note = document.createElement("span");
    note.textContent = actions.length
      ? "按顺序完成，数据会自动串联到对应版本"
      : "当前周期数据已准备齐全";
    head.append(title, note);

    const list = document.createElement("div");
    list.className = "center-next-list";
    if (!actions.length) {
      const empty = document.createElement("div");
      empty.className = "center-next-empty";
      empty.textContent = "本周期所有关键数据都已就绪，可以继续审核或导出。";
      list.append(empty);
    } else {
      actions.forEach((action, index) => {
        const item = document.createElement("div");
        item.className = "center-next-item";
        const number = document.createElement("span");
        number.className = "center-next-index";
        number.textContent = String(index + 1);
        const copy = document.createElement("span");
        copy.className = "center-next-copy";
        const label = document.createElement("strong");
        label.textContent = action.label;
        const detail = document.createElement("small");
        detail.textContent = action.detail || "";
        copy.append(label, detail);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-ghost btn-small";
        button.textContent = "去处理";
        button.addEventListener("click", () => handleCenterAction(action));
        item.append(number, copy, button);
        list.append(item);
      });
    }
    els.centerNext.replaceChildren(head, list);
  }

  function handleCenterAction(action) {
    if (action.action === "create_month" || action.action === "create_week") {
      enterSettings("calendar");
      toast("请在访销日历中设定版本周期", "success", 3600);
      return;
    }
    if (action.action === "upload") {
      openUploadWizard(action.dataset);
      return;
    }
    if (action.action === "review") {
      const card = findCenterCard(action.dataset);
      if (card?.effective) {
        openDatasetVersion(action.dataset, card.effective.id);
      }
      return;
    }
    if (action.action === "edit_points") {
      activateModule("points");
    }
  }

  function findCenterCard(dataset) {
    const overview = centerState.overview;
    if (!overview) {
      return null;
    }
    return [...overview.month_cards, ...overview.week_cards].find(
      (card) => card.dataset === dataset
    );
  }

  function renderCenterPipeline() {
    const overview = centerState.overview;
    const columns = [
      buildBaseColumn(overview),
      buildDatasetColumn("月度数据", "构建本月数据基线", overview?.month_cards || [], "month"),
      buildDatasetColumn("周度数据", "基于月度基线更新", overview?.week_cards || [], "week"),
    ];
    els.centerPipeline.replaceChildren(...columns);
  }

  function buildBaseColumn(overview) {
    const column = document.createElement("section");
    column.className = "pipeline-column";
    const head = pipelineHead("基础规则", "长期有效，月度大版本引用其快照", "基础");
    const card = document.createElement("div");
    card.className = "dataset-card";
    const pointRange = overview?.point_range;
    card.classList.add(pointRange ? "is-ready" : "is-missing");

    const cardHead = document.createElement("div");
    cardHead.className = "dataset-card-head";
    const titleWrap = document.createElement("span");
    titleWrap.className = "dataset-card-title";
    titleWrap.innerHTML = `<span class="dataset-dot"></span><strong>积分区间</strong>`;
    const badge = document.createElement("span");
    badge.className = "dataset-status";
    badge.textContent = pointRange ? "已就绪" : "未设置";
    cardHead.append(titleWrap, badge);

    const meta = document.createElement("div");
    meta.className = "dataset-meta";
    if (pointRange) {
      meta.innerHTML =
        `<span>方案日期 <strong>${pointRange.version_key}</strong></span>` +
        `<span>区间数 ${pointRange.total_rows} · 更新 ${pointRange.uploaded_at || "—"}</span>`;
    } else {
      meta.textContent = "尚未配置积分区间，客户积分将无法按区间分档。";
    }

    const actions = document.createElement("div");
    actions.className = "dataset-actions";
    const settingsButton = document.createElement("button");
    settingsButton.type = "button";
    settingsButton.className = "btn btn-ghost btn-small";
    settingsButton.textContent = "去设置";
    settingsButton.addEventListener("click", () =>
      enterSettings("point-range")
    );
    actions.append(settingsButton);

    card.append(cardHead, meta, actions);
    column.append(head, card);
    return column;
  }

  function buildDatasetColumn(title, subtitle, cards, level) {
    const column = document.createElement("section");
    column.className = "pipeline-column";
    column.append(
      pipelineHead(
        title,
        subtitle,
        level === "month" ? "基线" : "执行"
      )
    );

    const hasCycle =
      level === "month"
        ? Boolean(centerState.overview?.month_cycle)
        : Boolean(centerState.overview?.week_cycle);

    if (!hasCycle) {
      column.append(
        emptyCenterHint(
          level === "month"
            ? "请先新建月度大版本，再上传月度数据。"
            : "请先新建周度小版本，再上传本周数据。"
        )
      );
      return column;
    }

    for (const card of cards) {
      column.append(renderDatasetCard(card, level));
    }
    return column;
  }

  function pipelineHead(title, subtitle, flow) {
    const head = document.createElement("div");
    head.className = "pipeline-column-head";
    const copy = document.createElement("div");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const text = document.createElement("p");
    text.textContent = subtitle;
    copy.append(heading, text);
    const chip = document.createElement("span");
    chip.className = "pipeline-flow";
    chip.textContent = flow;
    head.append(copy, chip);
    return head;
  }

  function renderDatasetCard(card, level) {
    const meta = CENTER_DATASETS[card.dataset] || {};
    const status = CENTER_STATUS[card.status] || CENTER_STATUS.missing;
    const element = document.createElement("article");
    element.className = `dataset-card ${status.className}`;
    if (meta.autoNote) {
      element.classList.add("is-auto");
    }

    const head = document.createElement("div");
    head.className = "dataset-card-head";
    const titleWrap = document.createElement("span");
    titleWrap.className = "dataset-card-title";
    titleWrap.innerHTML = `<span class="dataset-dot"></span><strong>${card.label}</strong>`;
    const badge = document.createElement("span");
    badge.className = "dataset-status";
    badge.textContent = status.label;
    head.append(titleWrap, badge);

    const metaBox = document.createElement("div");
    metaBox.className = "dataset-meta";
    if (card.effective) {
      metaBox.innerHTML =
        `<span>当前版本 <strong>${formatCenterVersion(card.effective.version_key)}</strong></span>` +
        `<span>上传 ${card.effective.uploaded_at || "—"}` +
        ` · 记录 ${card.effective.total_rows}` +
        (card.pending_rows ? ` · 待审 ${card.pending_rows}` : "") +
        `</span>` +
        (card.versions_count > 1
          ? `<span>本周期共 ${card.versions_count} 个版本</span>`
          : "");
    } else {
      metaBox.textContent = "尚未上传";
    }

    const deps = document.createElement("div");
    deps.className = "dataset-deps";
    for (const dep of meta.deps || []) {
      const chip = document.createElement("span");
      chip.className = `dep-chip${dep.gate === "hard" ? " is-hard" : ""}`;
      chip.textContent = `${dep.label} ${dep.gate === "hard" ? "强依赖" : "弱依赖"}`;
      deps.append(chip);
    }

    const actions = document.createElement("div");
    actions.className = "dataset-actions";

    if (card.effective) {
      const viewButton = document.createElement("button");
      viewButton.type = "button";
      viewButton.className = "btn btn-ghost btn-small";
      viewButton.textContent = "查看";
      viewButton.addEventListener("click", () =>
        openDatasetVersion(card.dataset, card.effective.id)
      );
      actions.append(viewButton);
    }

    if (meta.uploadable) {
      const uploadButton = document.createElement("button");
      uploadButton.type = "button";
      uploadButton.className = "btn btn-ghost btn-small";
      uploadButton.textContent = card.effective ? "上传更新" : "上传";
      uploadButton.addEventListener("click", () =>
        openUploadWizard(card.dataset)
      );
      actions.append(uploadButton);
    } else if (card.dataset === "product_point") {
      const openButton = document.createElement("button");
      openButton.type = "button";
      openButton.className = "btn btn-ghost btn-small";
      openButton.textContent = "打开商品积分";
      openButton.addEventListener("click", () => activateModule("points"));
      actions.append(openButton);
    } else if (card.dataset === "product_point_small") {
      const editButton = document.createElement("button");
      editButton.type = "button";
      editButton.className = "btn btn-ghost btn-small";
      editButton.textContent = "维护本期";
      editButton.addEventListener("click", () => activateModule("points"));
      actions.append(editButton);
    }

    if (card.versions_count > 0) {
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除当前生效版本";
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", () => {
        if (card.effective) {
          askDeleteCenterVersion(
            card.dataset,
            card.effective.id,
            `${card.label} ${formatCenterVersion(card.effective.version_key)}`
          );
        }
      });
      actions.append(deleteButton);
    }

    element.append(head, metaBox);
    if (deps.children.length) {
      element.append(deps);
    }
    if (meta.autoNote) {
      const note = document.createElement("span");
      note.className = "dataset-auto-note";
      note.textContent = meta.autoNote;
      element.append(note);
    }
    element.append(actions);
    return element;
  }

  function renderCenterTimeline() {
    const overview = centerState.overview;
    els.centerTimeline.replaceChildren();
    if (!overview?.months.length) {
      els.centerTimeline.append(
        emptyCenterHint("创建月度大版本后，这里会显示月份与周度版本时间轴。")
      );
      return;
    }
    for (const month of overview.months) {
      const block = document.createElement("div");
      block.className = "timeline-month";
      if (month.id === overview.month_cycle?.id) {
        block.classList.add("is-active");
      }
      const head = document.createElement("div");
      head.className = "timeline-month-head";
      const label = document.createElement("strong");
      label.textContent = month.label;
      const range = document.createElement("span");
      range.textContent = `${month.period_start} ~ ${month.period_end}`;
      head.append(label, range);
      head.addEventListener("click", () => loadCenter(month.id, null));

      const weeks = document.createElement("div");
      weeks.className = "timeline-weeks";
      const monthWeeks = centerState.weekCycles.filter(
        (week) => week.parent_id === month.id
      );
      if (!monthWeeks.length) {
        const empty = document.createElement("span");
        empty.className = "timeline-week is-empty";
        empty.textContent = "尚无周度版本";
        weeks.append(empty);
      } else {
        for (const week of monthWeeks) {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "timeline-week";
          chip.textContent = week.label;
          if (week.id === overview.week_cycle?.id) {
            chip.classList.add("is-active");
          }
          chip.addEventListener("click", (event) => {
            event.stopPropagation();
            loadCenter(month.id, week.id);
          });
          weeks.append(chip);
        }
      }
      block.append(head, weeks);
      els.centerTimeline.append(block);
    }
  }

  async function loadCenterTree(monthId) {
    try {
      const tree = await api(`/api/version-center/tree/${monthId}`);
      if (state.module !== "center" || centerState.monthId !== monthId) {
        return;
      }
      centerState.tree = tree;
      renderCenterTree();
    } catch (error) {
      toast(`无法读取版本树：${error.message}`, "error", 6000);
    }
  }

  function renderCenterTree() {
    const tree = centerState.tree;
    els.centerTree.replaceChildren();
    if (!tree) {
      return;
    }
    const month = document.createElement("div");
    month.className = "tree-month";
    const head = document.createElement("div");
    head.className = "tree-month-head";
    const title = document.createElement("span");
    title.textContent = `${tree.month_cycle.label} · ${tree.month_cycle.period_start} ~ ${tree.month_cycle.period_end}`;
    head.append(title);

    const body = document.createElement("div");
    body.className = "tree-body";
    for (const group of tree.month_datasets) {
      body.append(renderTreeGroup(group));
    }
    const weeks = document.createElement("div");
    weeks.className = "tree-weeks";
    if (!tree.weeks.length) {
      weeks.append(emptyCenterHint("该月还没有周度小版本。"));
    } else {
      for (const week of tree.weeks) {
        weeks.append(renderTreeWeek(week));
      }
    }
    body.append(weeks);
    month.append(head, body);
    els.centerTree.append(month);
  }

  function renderTreeGroup(group) {
    const element = document.createElement("div");
    element.className = "tree-group";
    const title = document.createElement("div");
    title.className = "tree-group-title";
    title.innerHTML = `<span>${group.label}</span><span>${group.versions.length} 个版本</span>`;
    element.append(title);
    if (!group.versions.length) {
      element.append(emptyCenterHint("暂无版本"));
      return element;
    }
    for (const version of group.versions) {
      element.append(renderTreeVersion(group.dataset, version));
    }
    return element;
  }

  function renderTreeVersion(dataset, version) {
    const row = document.createElement("div");
    row.className = "tree-version";
    if (version.is_effective) {
      row.classList.add("is-effective");
    }
    const copy = document.createElement("div");
    copy.className = "tree-version-copy";
    const title = document.createElement("strong");
    title.textContent =
      formatCenterVersion(version.version_key) +
      (version.is_effective ? " · 当前生效" : "");
    const sub = document.createElement("small");
    sub.textContent =
      `${version.uploaded_at || "—"} · 记录 ${version.total_rows}` +
      (version.pending_rows ? ` · 待审 ${version.pending_rows}` : "");
    copy.append(title, sub);

    const actions = document.createElement("span");
    const viewButton = document.createElement("button");
    viewButton.type = "button";
    viewButton.className = "icon-btn";
    viewButton.title = "查看该版本";
    viewButton.innerHTML = `
      <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
        <path d="M4 12s3-6 8-6 8 6 8 6-3 6-8 6-8-6-8-6Z" fill="none" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="2.4" fill="none" stroke="currentColor" stroke-width="1.6"/>
      </svg>`;
    viewButton.addEventListener("click", () =>
      openDatasetVersion(dataset, version.id)
    );
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "icon-btn";
    deleteButton.title = "删除该版本";
    deleteButton.innerHTML = TRASH_ICON;
    deleteButton.addEventListener("click", () =>
      askDeleteCenterVersion(
        dataset,
        version.id,
        `${CENTER_DATASETS[dataset]?.label || dataset} ${formatCenterVersion(version.version_key)}`
      )
    );
    actions.append(viewButton, deleteButton);
    row.append(copy, actions);
    return row;
  }

  function renderTreeWeek(week) {
    const element = document.createElement("div");
    element.className = "tree-week";
    const head = document.createElement("div");
    head.className = "tree-week-head";
    const title = document.createElement("span");
    title.textContent = `${week.label} · ${week.period_start} ~ ${week.period_end}`;
    head.append(title);

    const body = document.createElement("div");
    body.className = "tree-body";
    for (const group of week.datasets) {
      body.append(renderTreeGroup(group));
    }
    element.append(head, body);
    return element;
  }

  function emptyCenterHint(text) {
    const empty = document.createElement("div");
    empty.className = "tree-empty";
    empty.textContent = text;
    return empty;
  }

  async function openDatasetVersion(dataset, versionId) {
    const meta = CENTER_DATASETS[dataset];
    if (!meta) {
      return;
    }
    if (dataset === "product_point_small") {
      try {
        const data = await api(
          `/api/product-points/small-versions/${versionId}`
        );
        await activateModule("points");
        await selectPointsVersion(data.version.id);
        await viewPointsSmallVersion(versionId);
      } catch (error) {
        toast(error.message, "error", 6000);
      }
      return;
    }
    if (dataset === "product_point") {
      await activateModule("points");
      await selectPointsVersion(versionId);
      return;
    }
    await activateModule(meta.module);
    await selectVersion(versionId);
  }

  async function bindPointRange(cycleId, pointRangeId) {
    try {
      await api(`/api/version-center/cycles/${cycleId}/point-range`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ point_range_version_id: pointRangeId }),
      });
      toast("已更新本月积分区间引用", "success");
      await loadCenter(centerState.monthId, centerState.weekId);
    } catch (error) {
      toast(error.message, "error", 6000);
    }
  }

  // ---------- center delete ----------

  function askDeleteCenterVersion(dataset, versionId, label) {
    openConfirm({
      title: "删除数据版本",
      text: `将删除「${label}」这个版本，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteCenterVersion(dataset, versionId),
    });
  }

  async function deleteCenterVersion(dataset, versionId, force = false) {
    setLoading(true);
    try {
      const suffix = force ? "?force=true" : "";
      await api(
        `/api/version-center/versions/${dataset}/${versionId}${suffix}`,
        { method: "DELETE" }
      );
      toast("数据版本已删除", "success");
      await loadCenter(centerState.monthId, centerState.weekId);
    } catch (error) {
      if (error.detail?.code === "referenced" && !force) {
        const labels = (error.detail.references || [])
          .map((item) => item.label)
          .join("、");
        openConfirm({
          title: "该版本仍被下游引用",
          text:
            `${error.message}` +
            (labels ? `：${labels}。` : "。") +
            "下游数据会保留，并标记为“来源已失效”。",
          confirmLabel: "仍要删除",
          danger: true,
          action: () => deleteCenterVersion(dataset, versionId, true),
        });
      } else {
        toast(error.message, "error", 6000);
      }
    } finally {
      setLoading(false);
    }
  }

  function askDeleteCenterCycle(cycle) {
    const isMonth = cycle.level === "month";
    openConfirm({
      title: `删除${isMonth ? "月度大版本" : "周度小版本"}「${cycle.label}」`,
      text:
        "只有周期内没有任何数据版本" +
        (isMonth ? "和下级周度小版本" : "") +
        "时才允许删除。请先清理周期内的版本。",
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteCenterCycle(cycle),
    });
  }

  async function deleteCenterCycle(cycle) {
    setLoading(true);
    try {
      await api(`/api/version-center/cycles/${cycle.id}`, {
        method: "DELETE",
      });
      toast("周期已删除", "success");
      await loadCenter(
        cycle.level === "month" ? null : cycle.parent_id,
        null
      );
    } catch (error) {
      if (error.detail?.code === "cycle_not_empty") {
        const details = error.detail.details || [];
        const text = details
          .slice(0, 4)
          .map((item) =>
            item.type === "cycle"
              ? `下级周期「${item.label}」`
              : `${item.label}版本`
          )
          .join("、");
        toast(
          `无法删除：周期内仍有 ${text}${details.length > 4 ? " 等" : ""}`,
          "error",
          7000
        );
      } else {
        toast(error.message, "error", 6000);
      }
    } finally {
      setLoading(false);
    }
  }

  // ---------- cycle modal ----------

  async function openCycleModal(level, options = {}) {
    const cycle = options.cycle || null;
    let months = centerState.overview?.months || [];
    if (level === "week" || cycle?.level === "week") {
      try {
        months = await api("/api/version-center/cycles?level=month");
      } catch (error) {
        months = [];
      }
    }
    els.cycleLevel.value = level;
    els.cycleId.value = cycle ? String(cycle.id) : "";
    calendarState.editingCycle = cycle;
    els.cycleError.textContent = "";
    els.cycleError.classList.add("hidden");
    els.cycleLabel.value = cycle?.label || "";
    els.cycleDescription.value = cycle?.description || "";
    els.cycleRemark.value = cycle?.remark || "";

    const showPointRange = Boolean(cycle && cycle.level === "month");
    els.cyclePointRangeField.classList.toggle("hidden", !showPointRange);
    els.cyclePointRange.replaceChildren();
    els.cyclePointRange.append(new Option("跟随最新方案", ""));
    if (showPointRange) {
      for (const version of calendarState.pointRanges || []) {
        els.cyclePointRange.append(
          new Option(
            `${version.plan_date}（${version.segment_count} 段）`,
            String(version.id)
          )
        );
      }
      els.cyclePointRange.value = cycle.point_range_version_id
        ? String(cycle.point_range_version_id)
        : "";
    }

    const hasChildren =
      cycle?.level === "month" &&
      (calendarState.data?.cycles || []).some(
        (item) => item.level === "week" && item.parent_id === cycle.id
      );
    els.cycleDelete.classList.toggle("hidden", !cycle);
    const canDelete = Boolean(
      cycle && cycle.status === "empty" && !hasChildren
    );
    els.cycleDelete.disabled = !canDelete;
    els.cycleDelete.title = !cycle
      ? ""
      : cycle.status !== "empty"
        ? "周期内已有数据，请先清理版本"
        : hasChildren
          ? "请先删除该月下的周度小版本"
          : "删除该空周期";

    const today = options.presetDate || todayValue();
    if (level === "month") {
      els.cycleTitle.textContent = cycle ? "编辑月度大版本" : "新建月度大版本";
      els.cycleText.textContent =
        "月度大版本是数据版本的基础容器，可自定义起止日期（允许跨月）。";
      els.cycleMonthField.classList.remove("hidden");
      els.cycleParentField.classList.add("hidden");
      els.cycleStartField.classList.remove("hidden");
      els.cycleEndField.classList.remove("hidden");
      const start = cycle?.period_start || `${today.slice(0, 7)}-01`;
      const end = cycle?.period_end || monthEnd(start);
      els.cycleMonth.value = start.slice(0, 7);
      els.cycleStart.value = start;
      els.cycleEnd.value = end;
    } else {
      els.cycleTitle.textContent = cycle ? "编辑周度小版本" : "新建周度小版本";
      els.cycleText.textContent =
        "周度小版本必须归属某个月度大版本，可自定义起止日期。";
      els.cycleMonthField.classList.add("hidden");
      els.cycleParentField.classList.remove("hidden");
      els.cycleStartField.classList.remove("hidden");
      els.cycleEndField.classList.remove("hidden");
      els.cycleParent.replaceChildren();
      for (const month of months) {
        els.cycleParent.append(new Option(month.label, String(month.id)));
      }
      const presetParent = months.find(
        (month) =>
          month.period_start <= today && month.period_end >= today
      );
      const parentId =
        cycle?.parent_id ||
        (presetParent ? presetParent.id : null) ||
        centerState.monthId ||
        (months[0] ? months[0].id : null);
      if (parentId) {
        els.cycleParent.value = String(parentId);
      }
      const parent = months.find((month) => month.id === parentId);
      let start = cycle?.period_start || today;
      if (parent && start < parent.period_start) {
        start = parent.period_start;
      }
      if (parent && start > parent.period_end) {
        start = parent.period_end;
      }
      els.cycleStart.value = start;
      els.cycleEnd.value = cycle?.period_end || addDays(start, 6);
    }
    els.cycleConfirm.textContent = cycle ? "保存" : "创建";
    els.cycleOverlay.classList.remove("hidden");
    els.cycleConfirm.focus();
  }

  function monthEnd(value) {
    const date = new Date(`${value}T00:00:00`);
    date.setMonth(date.getMonth() + 1, 0);
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function closeCycleModal() {
    els.cycleOverlay.classList.add("hidden");
    calendarState.editingCycle = null;
  }

  function deleteEditingCycle() {
    const cycle = calendarState.editingCycle;
    if (!cycle) {
      return;
    }
    openConfirm({
      title: "删除版本周期",
      text: `将删除「${cycle.label}」这个空周期，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: async () => {
        try {
          await api(`/api/version-center/cycles/${cycle.id}`, {
            method: "DELETE",
          });
          toast("周期已删除", "success");
          calendarState.selectedId = null;
          closeCycleModal();
          await loadCalendar();
        } catch (error) {
          toast(error.message, "error", 6000);
        }
      },
    });
  }

  async function confirmCycle() {
    const level = els.cycleLevel.value;
    const editingId = els.cycleId.value;
    if (!els.cycleStart.value || !els.cycleEnd.value) {
      showCycleError("请填写周期起止日期");
      return;
    }
    if (els.cycleEnd.value < els.cycleStart.value) {
      showCycleError("周期结束日期不能早于开始日期");
      return;
    }
    const payload = {
      label: els.cycleLabel.value.trim() || undefined,
      description: els.cycleDescription.value.trim(),
      remark: els.cycleRemark.value.trim(),
      period_start: els.cycleStart.value,
      period_end: els.cycleEnd.value,
    };
    if (level === "week") {
      if (!els.cycleParent.value) {
        showCycleError("请选择所属月度大版本");
        return;
      }
      payload.parent_id = Number(els.cycleParent.value);
    }
    if (
      editingId &&
      level === "month" &&
      !els.cyclePointRangeField.classList.contains("hidden")
    ) {
      payload.point_range_version_id = els.cyclePointRange.value
        ? Number(els.cyclePointRange.value)
        : null;
      payload.update_point_range = true;
    }
    try {
      if (editingId) {
        await api(`/api/version-center/cycles/${editingId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        toast("周期已保存", "success");
      } else {
        payload.level = level;
        await api("/api/version-center/cycles", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        toast("周期已创建", "success");
      }
      closeCycleModal();
      await loadCalendar();
    } catch (error) {
      showCycleError(error.message);
    }
  }

  function showCycleError(message) {
    els.cycleError.textContent = message;
    els.cycleError.classList.remove("hidden");
  }

  // ---------- upload wizard ----------

  function openUploadWizard(dataset, presetFile = null) {
    const meta = CENTER_DATASETS[dataset];
    const config = CENTER_UPLOAD[dataset];
    if (!meta || !config) {
      toast("该数据由系统自动生成，无需单独上传", "error", 5000);
      return;
    }
    const overview = centerState.overview;
    if (!overview?.months.length) {
      toast("请先新建月度大版本", "error", 5000);
      openCycleModal("month");
      return;
    }

    wizardState.dataset = dataset;
    wizardState.file = presetFile || null;
    wizardState.check = null;
    wizardState.cycleId = null;
    els.wizardTitle.textContent = `上传${meta.label}`;
    els.wizardSubtitle.textContent =
      meta.level === "month"
        ? "选择所属月度大版本，系统会先检查上游依赖。"
        : "选择所属月度大版本和本周小版本，系统会先检查上游依赖。";
    els.wizardError.textContent = "";
    els.wizardError.classList.add("hidden");
    els.wizardFile.accept = config.accept;
    els.wizardFile.value = "";
    els.wizardFileName.textContent = presetFile
      ? presetFile.name
      : "点击选择文件";
    els.wizardFileHint.textContent =
      config.accept === ".xlsx" ? "支持 .xlsx 文件" : "支持 .xls / .xlsx 文件";

    els.wizardMonth.replaceChildren();
    for (const month of overview.months) {
      els.wizardMonth.append(new Option(month.label, String(month.id)));
    }
    if (centerState.monthId) {
      els.wizardMonth.value = String(centerState.monthId);
    }

    els.wizardWeekField.classList.toggle(
      "hidden",
      meta.level !== "week"
    );
    fillWizardWeeks();
    renderWizardExtra();
    els.wizardOverlay.classList.remove("hidden");
    refreshWizardDeps();
    updateWizardConfirm();
  }

  function fillWizardWeeks() {
    els.wizardWeek.replaceChildren();
    const monthId = Number(els.wizardMonth.value);
    const weeks = centerState.weekCycles.filter(
      (week) => week.parent_id === monthId
    );
    if (!weeks.length) {
      els.wizardWeek.append(new Option("请先新建小版本", ""));
      els.wizardWeek.disabled = true;
      return;
    }
    els.wizardWeek.disabled = false;
    for (const week of weeks) {
      els.wizardWeek.append(new Option(week.label, String(week.id)));
    }
    const preferred =
      centerState.weekId && weeks.some((week) => week.id === centerState.weekId)
        ? centerState.weekId
        : weeks[0].id;
    els.wizardWeek.value = String(preferred);
  }

  function wizardSelectedCycleId() {
    const meta = CENTER_DATASETS[wizardState.dataset];
    if (!meta) {
      return null;
    }
    if (meta.level === "month") {
      return els.wizardMonth.value ? Number(els.wizardMonth.value) : null;
    }
    return els.wizardWeek.value ? Number(els.wizardWeek.value) : null;
  }

  function selectedMonthCycle() {
    const id = Number(els.wizardMonth.value);
    return (centerState.overview?.months || []).find(
      (month) => month.id === id
    );
  }

  function selectedWeekCycle() {
    const id = Number(els.wizardWeek.value);
    return centerState.weekCycles.find((week) => week.id === id);
  }

  function renderWizardExtra() {
    els.wizardExtra.replaceChildren();
    const dataset = wizardState.dataset;
    if (dataset === "inventory") {
      const week = selectedWeekCycle();
      const label = document.createElement("label");
      label.className = "date-field";
      label.innerHTML = "<span>库存快照日期</span>";
      const input = document.createElement("input");
      input.type = "date";
      input.id = "wizardSnapshotDate";
      input.value = week?.period_end || todayValue();
      label.append(input);
      els.wizardExtra.append(label);
    } else if (dataset === "price") {
      const month = selectedMonthCycle();
      const label = document.createElement("label");
      label.className = "date-field";
      label.innerHTML = "<span>价格归属月份</span>";
      const input = document.createElement("input");
      input.type = "text";
      input.id = "wizardPriceMonth";
      input.readOnly = true;
      input.value = month ? month.period_start.slice(0, 7) : "";
      label.append(input);
      els.wizardExtra.append(label);
    }
  }

  async function refreshWizardDeps() {
    const cycleId = wizardSelectedCycleId();
    wizardState.cycleId = cycleId;
    wizardState.check = null;
    els.wizardDeps.replaceChildren();
    if (!cycleId) {
      const hint = document.createElement("div");
      hint.className = "wizard-deps-title";
      hint.textContent = "请先选择版本周期";
      els.wizardDeps.append(hint);
      updateWizardConfirm();
      return;
    }
    const loading = document.createElement("div");
    loading.className = "wizard-deps-title";
    loading.textContent = "正在检查上游依赖…";
    els.wizardDeps.append(loading);
    try {
      const check = await api("/api/version-center/upload-check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset: wizardState.dataset,
          cycle_id: cycleId,
        }),
      });
      wizardState.check = check;
      renderWizardDeps(check);
    } catch (error) {
      const hint = document.createElement("div");
      hint.className = "wizard-deps-title";
      hint.textContent = error.message;
      els.wizardDeps.replaceChildren(hint);
    }
    updateWizardConfirm();
  }

  function renderWizardDeps(check) {
    els.wizardDeps.replaceChildren();
    const title = document.createElement("div");
    title.className = "wizard-deps-title";
    title.textContent = "上游依赖检查";
    els.wizardDeps.append(title);
    if (!check.items.length) {
      const ok = document.createElement("div");
      ok.className = "wizard-deps-ok";
      ok.textContent = "该数据没有上游依赖，可以直接上传。";
      els.wizardDeps.append(ok);
      return;
    }
    for (const item of check.items) {
      const row = document.createElement("div");
      row.className = "wizard-dep";
      const name = document.createElement("span");
      name.className = "wizard-dep-name";
      name.innerHTML = `${item.label}<span class="dep-chip${item.gate === "hard" ? " is-hard" : ""}">${item.gate === "hard" ? "强依赖" : "弱依赖"}</span>`;
      const status = document.createElement("span");
      status.className = "wizard-dep-status";
      if (item.status === "ready") {
        status.textContent = `已就绪 · ${formatCenterVersion(item.version_key)}`;
      } else if (item.status === "anomaly") {
        status.textContent = "有异常，仍可继续";
        status.classList.add("is-soft");
      } else if (item.gate === "hard") {
        status.textContent = "缺失，必须先上传";
        status.classList.add("is-missing");
      } else {
        status.textContent = "未设置，可继续";
        status.classList.add("is-soft");
      }
      row.append(name, status);
      els.wizardDeps.append(row);
    }
    if (check.hard_missing.length) {
      const hint = document.createElement("div");
      hint.className = "wizard-dep-status is-missing";
      hint.textContent = "请先关闭本窗口，上传上游数据后再回来。";
      els.wizardDeps.append(hint);
    } else if (check.soft_missing.length) {
      const hint = document.createElement("div");
      hint.className = "wizard-dep-status is-soft";
      hint.textContent = "弱依赖未设置，上传后会标记基线不完整。";
      els.wizardDeps.append(hint);
    }
  }

  function updateWizardConfirm() {
    const check = wizardState.check;
    const ready =
      Boolean(wizardState.file) &&
      Boolean(wizardState.cycleId) &&
      Boolean(check?.ok);
    els.wizardConfirm.disabled = !ready;
  }

  function closeUploadWizard() {
    els.wizardOverlay.classList.add("hidden");
    wizardState.dataset = null;
    wizardState.file = null;
    wizardState.cycleId = null;
    wizardState.check = null;
  }

  function showWizardError(message) {
    els.wizardError.textContent = message;
    els.wizardError.classList.remove("hidden");
  }

  async function submitWizardUpload() {
    const dataset = wizardState.dataset;
    const file = wizardState.file;
    const cycleId = wizardState.cycleId;
    if (!dataset || !file || !cycleId) {
      return;
    }
    const config = CENTER_UPLOAD[dataset];
    const meta = CENTER_DATASETS[dataset];
    const formData = new FormData();
    formData.append("file", file, file.name);
    formData.append("cycle_id", String(cycleId));

    if (dataset === "inventory") {
      const dateInput = document.getElementById("wizardSnapshotDate");
      if (!dateInput?.value) {
        showWizardError("请选择库存快照日期");
        return;
      }
      formData.append("snapshot_date", dateInput.value);
    }
    if (dataset === "price") {
      const month = selectedMonthCycle();
      if (!month) {
        showWizardError("请选择价格所属月份");
        return;
      }
      formData.append("price_month", month.period_start.slice(0, 7));
    }

    setUploading(true);
    els.wizardConfirm.disabled = true;
    els.wizardError.classList.add("hidden");
    try {
      const version = await api(config.url, {
        method: "POST",
        body: formData,
      });
      closeUploadWizard();
      const pending = version.pending_rows || 0;
      toast(
        `导入成功：${version.total_rows || 0} 条记录` +
          (pending ? `，其中 ${pending} 条待审核` : "，全部校验通过"),
        "success",
        5200
      );
      if (version.product_point_error) {
        toast(
          `商品积分生成失败：${version.product_point_error}`,
          "error",
          7000
        );
      }
      if (state.module === "center") {
        await loadCenter(centerState.monthId, centerState.weekId);
      } else if (state.module === "points") {
        await loadPointsVersions();
      } else if (state.module === meta.module) {
        await loadVersions();
      }
    } catch (error) {
      if (error.detail?.code === "dependency") {
        const missing = (error.detail.missing || [])
          .map((item) => item.label)
          .join("、");
        showWizardError(
          `${error.message}${missing ? `：${missing}` : ""}`
        );
        refreshWizardDeps();
      } else {
        showWizardError(error.message);
      }
    } finally {
      setUploading(false);
      updateWizardConfirm();
    }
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
      } else if (state.module === "price") {
        chips.append(miniChip(`SKU ${version.sku_count}`));
        if (version.inversion_count > 0) {
          chips.append(miniChip(`倒挂 ${version.inversion_count}`, true));
        }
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
    state.pageItems = [];
    state.selection.clear();
    renderBatchBar();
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
    els.addRecordBtn.disabled = true;
    els.importInnerCodesBtn?.classList.add("hidden");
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
    state.selection.clear();
    renderBatchBar();

    const version = state.versions.find((item) => item.id === versionId);
    if (version) {
      els.versionTitle.textContent = formatVersion(version.version_key);
      els.versionMeta.textContent =
        `${config().label} · ${version.source_filename} · ` +
        `上传于 ${version.uploaded_at} · 共 ${version.total_rows} 条记录`;
    }

    renderVersions();
    setControlsEnabled(true);
    els.addRecordBtn.disabled = !ADD_RECORD_CONFIGS[state.module];
    els.importInnerCodesBtn?.classList.toggle("hidden", state.module !== "product");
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
        if (Array.isArray(card.lines) && card.lines.length) {
          const breakdown = document.createElement("div");
          breakdown.className = "summary-breakdown";
          for (const line of card.lines) {
            const item = document.createElement("span");
            item.className = "summary-breakdown-line";
            item.textContent = line;
            breakdown.append(item);
          }
          element.append(breakdown);
        }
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

  function renderFilterOptions() {
    refreshFilterMarks();
  }

  function resetFilters(refresh = true) {
    state.filters = defaultFilters();
    state.page = 1;
    state.selection.clear();
    state.sort = {
      ...(config().defaultSort || { field: "row_no", order: "asc" }),
    };
    els.searchInput.value = "";
    renderTableHead();
    renderBatchBar();
    if (refresh) {
      refreshRecordsOnly();
    }
  }

  // ---------- records / table ----------

  function buildQueryPayload() {
    const filters = {};
    for (const [key, value] of Object.entries(state.filters)) {
      if (key !== "search" && Array.isArray(value) && value.length) {
        filters[key] = value;
      }
    }
    return {
      search: state.filters.search,
      filters,
      sort: state.sort.field,
      order: state.sort.order,
      page: state.page,
      page_size: state.pageSize,
    };
  }

  async function loadRecords(seq) {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    const payload = buildQueryPayload();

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
    state.pageItems = data.items || [];
    renderTable(data.items);
    renderPagination();
    renderBatchBar();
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
    if (item.review_status === "待审核" || item.tag === "异常") {
      tr.classList.add("row-anomaly");
    }
    if (item.review_status === "缺失") {
      tr.classList.add("row-missing");
    }
    tr.tabIndex = 0;
    tr.setAttribute("aria-label", "查看记录详情");

    const selectCell = document.createElement("td");
    selectCell.className = "select-col";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = state.selection.has(item.id);
    checkbox.disabled = Number(item.id) < 0;
    checkbox.setAttribute("aria-label", `选择第 ${item.row_no} 行`);
    checkbox.addEventListener("click", (event) => event.stopPropagation());
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        state.selection.add(item.id);
      } else {
        state.selection.delete(item.id);
      }
      syncSelectAllCheckbox();
      renderBatchBar();
    });
    selectCell.append(checkbox);
    tr.append(selectCell);

    for (const column of config().columns) {
      const td = document.createElement("td");
      if (column.className) {
        td.className = column.className;
      }

      if (column.type === "status") {
        if (item.tag === "异常") {
          const badge = document.createElement("span");
          badge.className = "badge badge-danger";
          badge.textContent = "异常";
          badge.title = "同时为启用的培育商品与激励商品";
          td.append(badge);
        } else {
          td.append(makeBadge(item));
        }
      } else if (column.type === "tag") {
        const chip = document.createElement("span");
        const tag = item.tag || "无";
        chip.className = `tag-chip is-${tag === "异常" ? "anomaly" : tag === "培育" ? "nurture" : tag === "激励" ? "incentive" : "none"}`;
        chip.textContent = tag;
        td.append(chip);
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
      } else if (column.type === "price-delta") {
        const value = item[column.key];
        const span = document.createElement("span");
        span.textContent = column.format
          ? column.format(value, item)
          : formatText(value);
        const numeric = Number(value);
        if (value === null || value === undefined) {
          span.className = "price-diff-flat";
        } else if (numeric > 0) {
          span.className = "price-diff-up";
        } else if (numeric < 0) {
          span.className = "price-diff-down";
        } else {
          span.className = "price-diff-flat";
        }
        td.append(span);
      } else if (column.type === "relation") {
        const value = item[column.key];
        const chip = document.createElement("span");
        const className =
          value === "倒挂"
            ? "is-inversion"
            : value === "溢价"
              ? "is-premium"
              : value === "未知"
                ? "is-unknown"
                : "is-flat";
        chip.className = `relation-chip ${className}`;
        chip.textContent = formatText(value);
        td.append(chip);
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
    els.pageSizeSelect.value = String(state.pageSize);
    els.pageJumpInput.value = String(state.page);
    els.pageJumpInput.max = String(totalPages);
    syncSelectAllCheckbox();
  }

  function pageItems(total, page, pageSize) {
    return {
      totalPages: Math.max(1, Math.ceil(total / pageSize)),
      start: (page - 1) * pageSize,
    };
  }

  function goToPage(value) {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    const page = Math.min(Math.max(1, Number(value) || 1), totalPages);
    if (page === state.page) {
      els.pageJumpInput.value = String(page);
      return;
    }
    state.page = page;
    refreshRecordsOnly();
  }

  function buildPageSelectCheckbox() {
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "page-select-all";
    checkbox.addEventListener("change", () => {
      for (const item of state.pageItems || []) {
        if (Number(item.id) < 0) {
          continue;
        }
        if (checkbox.checked) {
          state.selection.add(item.id);
        } else {
          state.selection.delete(item.id);
        }
      }
      renderTable(state.pageItems || []);
      renderBatchBar();
    });
    return checkbox;
  }

  function syncSelectAllCheckbox() {
    const checkbox = els.tableHeadRow.querySelector(".page-select-all");
    if (!checkbox) {
      return;
    }
    const items = state.pageItems || [];
    const selected = items.filter((item) => state.selection.has(item.id));
    checkbox.checked = items.length > 0 && selected.length === items.length;
    checkbox.indeterminate =
      selected.length > 0 && selected.length < items.length;
    checkbox.disabled = items.length === 0;
  }

  const SPREAD_FILTER_OPTIONS = [
    { value: "inversion", label: "倒挂（价差<0）" },
    { value: "premium", label: "溢价（价差>0）" },
    { value: "flat", label: "持平（价差=0）" },
  ];

  const POINTS_COLUMNS = [
    { key: "seq", label: "序号", className: "points-num", sort: "seq" },
    { key: "name", label: "商品名称", sort: "name" },
    { key: "manufacturer", label: "生产厂商", sort: "manufacturer" },
    { key: "price_class", label: "价类", sort: "price_class" },
    { key: "price_subclass", label: "价类细分", sort: "price_subclass" },
    {
      key: "wholesale_price",
      label: "批发价",
      className: "points-num",
      sort: "wholesale_price",
    },
    {
      key: "spread",
      label: "价差",
      className: "points-num",
      sort: "spread",
      filterKey: "spread",
      filterKind: "static",
      filterOptions: SPREAD_FILTER_OPTIONS,
    },
    {
      key: "loss_points",
      label: "亏损积分",
      className: "points-num",
      sort: "loss_points",
    },
    {
      key: "base_points",
      label: "基础积分",
      className: "points-num",
      sort: "base_points",
    },
    {
      key: "estimated_points",
      label: "测算积分",
      className: "points-num",
      sort: "estimated_points",
    },
    {
      key: "previous_points",
      label: "上期积分",
      className: "points-num",
      sort: "previous_points",
    },
    {
      key: "current_points",
      label: "本期积分",
      className: "points-num",
      sort: "current_points",
    },
    {
      key: "priority",
      label: "优先级",
      className: "points-priority",
      sort: "priority",
    },
    {
      key: "is_enabled",
      label: "是否启用",
      className: "points-flag",
      filterKind: "static",
      filterOptions: FLAG_FILTER_OPTIONS,
    },
    {
      key: "is_manual",
      label: "是否人工赋分",
      className: "points-flag",
      filterKind: "static",
      filterOptions: FLAG_FILTER_OPTIONS,
    },
    {
      key: "class_state",
      label: "分类状态",
      className: "points-class-col",
      filterKind: "static",
      filterOptions: CLASS_STATE_FILTER_OPTIONS,
    },
  ];

  const INCENTIVE_COLUMNS = [
    { key: "seq", label: "序号", className: "points-num", sort: "seq" },
    { key: "name", label: "商品名称", sort: "name" },
    { key: "manufacturer", label: "生产厂商", sort: "manufacturer" },
    { key: "price_class", label: "价类", sort: "price_class" },
    { key: "price_subclass", label: "价类细分", sort: "price_subclass" },
    {
      key: "wholesale_price",
      label: "批发价",
      className: "points-num",
      sort: "wholesale_price",
    },
    {
      key: "spread",
      label: "顺价价差",
      className: "points-num",
      sort: "spread",
      filterKey: "spread",
      filterKind: "static",
      filterOptions: SPREAD_FILTER_OPTIONS,
    },
    {
      key: "spread_points",
      label: "顺价积分",
      className: "points-num",
      sort: "spread_points",
    },
    {
      key: "estimated_points",
      label: "测算积分",
      className: "points-num",
      sort: "estimated_points",
    },
    {
      key: "previous_points",
      label: "上期积分",
      className: "points-num",
      sort: "previous_points",
    },
    {
      key: "current_points",
      label: "本期积分",
      className: "points-num",
      sort: "current_points",
    },
    {
      key: "priority",
      label: "优先级",
      className: "points-priority",
      sort: "priority",
    },
    {
      key: "is_enabled",
      label: "是否启用",
      className: "points-flag",
      filterKind: "static",
      filterOptions: FLAG_FILTER_OPTIONS,
    },
    {
      key: "is_manual",
      label: "是否人工赋分",
      className: "points-flag",
      filterKind: "static",
      filterOptions: FLAG_FILTER_OPTIONS,
    },
    {
      key: "class_state",
      label: "分类状态",
      className: "points-class-col",
      filterKind: "static",
      filterOptions: CLASS_STATE_FILTER_OPTIONS,
    },
  ];

  function columnFilterDef(column) {
    return {
      key: column.filterKey || column.key,
      label: column.label,
      kind: column.filterKind || "combo",
      options: column.filterOptions,
      valueField: column.key,
      dependsOn: column.dependsOn || [],
    };
  }

  function pointsFilterDefs() {
    return POINTS_COLUMNS.filter((column) => !column.noFilter).map(columnFilterDef);
  }

  function incentiveFilterDefs() {
    return INCENTIVE_COLUMNS.filter((column) => !column.noFilter).map(columnFilterDef);
  }

  function defaultColumnFilters(defs) {
    const filters = { search: "" };
    for (const def of defs) {
      filters[def.key] = [];
    }
    return filters;
  }

  function contextState(context) {
    if (context === "points") {
      return pointsState;
    }
    if (context === "incentive") {
      return incentiveState;
    }
    return state;
  }

  function contextDefs(context) {
    if (context === "points") {
      return pointsFilterDefs();
    }
    if (context === "incentive") {
      return incentiveFilterDefs();
    }
    return moduleFilterDefs();
  }

  function contextEntries(context) {
    if (context === "points") {
      return pointsState.entries || [];
    }
    if (context === "incentive") {
      return incentiveState.entries || [];
    }
    return [];
  }

  function filterValueMatchesEntry(entry, field, value, context) {
    if (field === "class_state") {
      return classificationStateOf(entry, context).value === value;
    }
    if (field === "spread") {
      const spread = entry.spread;
      if (value === "inversion") {
        return spread !== null && spread !== undefined && spread < 0;
      }
      if (value === "premium") {
        return spread !== null && spread !== undefined && spread > 0;
      }
      if (value === "flat") {
        return spread !== null && spread !== undefined && spread === 0;
      }
      return false;
    }
    return canonicalValue(entry[field]) === value;
  }

  function entryMatchesFilters(
    entry,
    filters,
    defs,
    context,
    excludeKey = null
  ) {
    for (const def of defs) {
      if (def.key === excludeKey) {
        continue;
      }
      const values = filters[def.key];
      if (!Array.isArray(values) || !values.length) {
        continue;
      }
      const field = def.valueField || def.key;
      if (
        !values.some((value) =>
          filterValueMatchesEntry(entry, field, canonicalValue(value), context)
        )
      ) {
        return false;
      }
    }
    return true;
  }

  function localFilterOptions(def, context) {
    if (def.kind === "static") {
      return (def.options || []).map((item) => ({
        value: String(item.value),
        label: item.label,
        count: null,
      }));
    }
    const filters = contextState(context).filters;
    const defs = contextDefs(context);
    const entries = contextEntries(context).filter((entry) =>
      entryMatchesFilters(entry, filters, defs, context, def.key)
    );
    const field = def.valueField || def.key;
    const counts = new Map();
    for (const entry of entries) {
      const value = canonicalValue(entry[field]);
      counts.set(value, (counts.get(value) || 0) + 1);
    }
    return Array.from(counts.entries())
      .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
      .map(([value, count]) => ({
        value,
        label: value === "" ? "（空值）" : value,
        count,
      }));
  }

  async function refreshFilterOptions() {
    const def = contextDefs(filterState.context).find(
      (item) => item.key === filterState.key
    );
    if (!def) {
      return;
    }
    const seq = ++filterState.seq;
    const keyword = els.filterPopoverSearch.value.trim();
    filterState.remote = false;
    if (def.kind === "static") {
      filterState.options = localFilterOptions(def, filterState.context);
      filterState.total = filterState.options.length;
      renderFilterPopoverOptions();
      return;
    }
    if (def.kind === "ranges") {
      filterState.options = (state.summary?.point_ranges || []).map((item) => ({
        value: String(item.seq),
        label: `第${item.seq}档 · ${item.label}（${item.count}）`,
        count: null,
      }));
      filterState.total = filterState.options.length;
      renderFilterPopoverOptions();
      return;
    }
    if (filterState.context === "table") {
      const versionId = state.activeVersionId;
      if (!versionId) {
        filterState.options = [];
        filterState.total = 0;
        renderFilterPopoverOptions();
        return;
      }
      const filters = {};
      for (const [key, value] of Object.entries(state.filters)) {
        if (key === "search" || key === def.key) {
          continue;
        }
        if (Array.isArray(value) && value.length) {
          filters[key] = value;
        }
      }
      showFilterOptionsLoading();
      try {
        const data = await api(
          `/api/filter-options/${config().key}/${versionId}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              field: def.valueField || def.key,
              search: keyword,
              filters,
              limit: 200,
            }),
          }
        );
        if (seq !== filterState.seq) {
          return;
        }
        filterState.remote = true;
        filterState.options = data.options || [];
        filterState.total = data.total || 0;
      } catch (error) {
        if (seq !== filterState.seq) {
          return;
        }
        filterState.options = [];
        filterState.total = 0;
        toast(`加载筛选选项失败：${error.message}`, "error", 5000);
      }
      renderFilterPopoverOptions();
      return;
    }
    filterState.options = localFilterOptions(def, filterState.context);
    filterState.total = filterState.options.length;
    renderFilterPopoverOptions();
  }

  function showFilterOptionsLoading() {
    els.filterPopoverOptions.replaceChildren();
    const loading = document.createElement("div");
    loading.className = "filter-option-empty";
    loading.textContent = "加载中…";
    els.filterPopoverOptions.append(loading);
  }

  function openFilterPopover(key, anchor, context = "table") {
    const def = contextDefs(context).find((item) => item.key === key);
    if (!def) {
      return;
    }
    filterState.open = true;
    filterState.key = key;
    filterState.context = context;
    filterState.anchor = anchor;
    filterState.temp = new Set(contextState(context).filters[key] || []);
    filterState.options = [];
    filterState.total = 0;
    filterState.remote = false;
    els.filterPopoverTitle.textContent = `筛选 · ${def.label}`;
    els.filterPopoverSearch.value = "";
    els.filterPopover.classList.remove("hidden");
    const rect = anchor.getBoundingClientRect();
    const width = 280;
    let left = rect.right - width;
    left = Math.max(12, Math.min(left, window.innerWidth - width - 12));
    const top = Math.min(rect.bottom + 8, window.innerHeight - 360);
    els.filterPopover.style.left = `${left}px`;
    els.filterPopover.style.top = `${Math.max(12, top)}px`;
    els.filterPopover.style.width = `${width}px`;
    els.filterPopoverSearch.focus();
    refreshFilterOptions();
  }

  function renderFilterPopoverOptions() {
    const keyword = els.filterPopoverSearch.value.trim().toLowerCase();
    const source = filterState.options || [];
    const options = keyword
      ? source.filter(
          (item) =>
            String(item.label).toLowerCase().includes(keyword) ||
            String(item.value).toLowerCase().includes(keyword)
        )
      : source;
    const visible = new Set(options.map((item) => item.value));
    const missing = Array.from(filterState.temp).filter(
      (value) => !visible.has(value)
    );
    els.filterPopoverOptions.replaceChildren();
    if (!options.length && !missing.length) {
      const empty = document.createElement("div");
      empty.className = "filter-option-empty";
      empty.textContent = "暂无可选项";
      els.filterPopoverOptions.append(empty);
      return;
    }
    const renderOption = (option) => {
      const label = document.createElement("label");
      label.className = "filter-option";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = option.value;
      checkbox.checked = filterState.temp.has(option.value);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) {
          filterState.temp.add(option.value);
        } else {
          filterState.temp.delete(option.value);
        }
      });
      const text = document.createElement("span");
      text.textContent =
        option.count === null || option.count === undefined
          ? option.label
          : `${option.label}（${option.count}）`;
      label.append(checkbox, text);
      els.filterPopoverOptions.append(label);
    };
    if (missing.length) {
      const hint = document.createElement("div");
      hint.className = "filter-option-group";
      hint.textContent = "已选";
      els.filterPopoverOptions.append(hint);
      for (const value of missing) {
        renderOption({
          value,
          label: value === "" ? "（空值）" : value,
          count: null,
        });
      }
    }
    for (const option of options) {
      renderOption(option);
    }
    if (filterState.remote && filterState.total > source.length) {
      const hint = document.createElement("div");
      hint.className = "filter-option-empty";
      hint.textContent =
        `共 ${filterState.total} 项，当前显示前 ${source.length} 项，可继续输入搜索`;
      els.filterPopoverOptions.append(hint);
    }
  }

  function closeFilterPopover() {
    filterState.open = false;
    els.filterPopover.classList.add("hidden");
  }

  function applyFilterPopover() {
    const contextData = contextState(filterState.context);
    contextData.filters[filterState.key] = Array.from(filterState.temp);
    closeFilterPopover();
    if (filterState.context === "points") {
      pointsFiltersChanged();
      return;
    }
    if (filterState.context === "incentive") {
      incentiveFiltersChanged();
      return;
    }
    state.page = 1;
    state.selection.clear();
    renderBatchBar();
    refreshFilterMarks();
    refreshRecordsOnly();
  }

  function renderBatchBar() {
    const count = state.selection.size;
    els.batchBar.classList.toggle("hidden", count === 0);
    els.batchSelectionInfo.textContent = `已选 ${count} 项`;
    const total = state.total || 0;
    const showSelectAll = count > 0 && count < total;
    els.batchSelectAll.classList.toggle("hidden", !showSelectAll);
    if (showSelectAll) {
      els.batchSelectAll.textContent = `选择全部 ${total} 条筛选结果`;
    }
    syncSelectAllCheckbox();
  }

  function selectAllFiltered() {
    if (!state.activeVersionId) {
      return;
    }
    setLoading(true);
    api(config().queryEndpoint(state.activeVersionId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...buildQueryPayload(),
        page: 1,
        page_size: 500,
      }),
    })
      .then(async (first) => {
        for (const item of first.items || []) {
          if (Number(item.id) >= 0) {
            state.selection.add(item.id);
          }
        }
        const pages = Math.ceil((first.total || 0) / 500);
        for (let page = 2; page <= pages; page += 1) {
          const data = await api(config().queryEndpoint(state.activeVersionId), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              ...buildQueryPayload(),
              page,
              page_size: 500,
            }),
          });
          for (const item of data.items || []) {
            if (Number(item.id) >= 0) {
              state.selection.add(item.id);
            }
          }
        }
        renderBatchBar();
        renderTable(state.pageItems || []);
      })
      .catch((error) => toast(error.message, "error", 6000))
      .finally(() => setLoading(false));
  }

  async function runBatchReview(action) {
    const ids = Array.from(state.selection);
    if (!ids.length || !state.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const result = await api(config().batchReviewEndpoint(state.activeVersionId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids, action }),
      });
      toast(
        `已更新 ${result.updated} 条记录` +
          (result.skipped ? `，跳过 ${result.skipped} 条无异常记录` : ""),
        "success",
        3600
      );
      state.selection.clear();
      await reloadCurrent();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function askBatchDelete() {
    const count = state.selection.size;
    if (!count) {
      return;
    }
    openConfirm({
      title: "删除所选记录",
      text:
        `将删除所选 ${count} 条记录，删除后无法恢复。` +
        "已生成的下游派生快照不会随之删除，请确认后再操作。",
      confirmLabel: "确认删除",
      danger: true,
      action: runBatchDelete,
    });
  }

  async function runBatchDelete() {
    const ids = Array.from(state.selection);
    if (!ids.length || !state.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const result = await api(config().batchDeleteEndpoint(state.activeVersionId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids }),
      });
      toast(`已删除 ${result.deleted} 条记录`, "success", 3600);
      state.selection.clear();
      await reloadCurrent();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function exportSelectedEndpoint(versionId) {
    if (state.module === "product") {
      return `/api/versions/${versionId}/products/export-selected`;
    }
    if (state.module === "inventory") {
      return (
        `${config().apiBase}/versions/${versionId}/records/export-selected` +
        `?unit=${state.inventoryUnit}`
      );
    }
    return `${config().apiBase}/versions/${versionId}/records/export-selected`;
  }

  async function exportSelected() {
    const ids = Array.from(state.selection);
    if (!ids.length || !state.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(exportSelectedEndpoint(state.activeVersionId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids }),
      });
      if (!response.ok) {
        throw new Error(`导出失败（${response.status}）`);
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const match = disposition.match(/filename\*=UTF-8''([^;]+)/);
      const filename = match
        ? decodeURIComponent(match[1])
        : `${config().label}_所选.xlsx`;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      toast("正在导出所选记录…", "success", 2600);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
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

  function buildHistoryBox(item) {
    if (config().historyKind === "price") {
      return buildPriceHistoryBox(item.barcode);
    }

    const code = item.code;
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

  function buildPriceHistoryBox(barcode) {
    const box = document.createElement("div");
    box.className = "history-box";

    const title = document.createElement("div");
    title.className = "history-title";
    title.textContent = "历史价格趋势";

    const body = document.createElement("div");
    body.className = "history-body";
    body.textContent = "正在加载历史版本…";

    const caption = document.createElement("div");
    caption.className = "history-caption";

    box.append(title, body, caption);

    api(`${config().apiBase}/history?barcode=${encodeURIComponent(barcode)}`)
      .then((points) => renderPriceHistory(body, caption, points || []))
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

  function renderPriceHistory(body, caption, points) {
    const series = points.filter(
      (point) =>
        point.market_retail_price !== null &&
        point.market_retail_price !== undefined &&
        point.market_circulation_price !== null &&
        point.market_circulation_price !== undefined
    );
    body.replaceChildren();
    caption.textContent = "";

    if (series.length < 2) {
      body.textContent = "暂无可对比的历史版本（至少需要 2 个月）";
      return;
    }

    const width = 460;
    const height = 96;
    const padX = 10;
    const padY = 12;
    const retailValues = series.map((point) =>
      Number(point.market_retail_price)
    );
    const circulationValues = series.map((point) =>
      Number(point.market_circulation_price)
    );
    const allValues = [...retailValues, ...circulationValues];
    const min = Math.min(...allValues);
    const max = Math.max(...allValues);
    const span = max - min || 1;

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("class", "sparkline");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      `零售价 ${formatPrice(retailValues[0])} 至 ` +
        `${formatPrice(retailValues[retailValues.length - 1])}，` +
        `流通价 ${formatPrice(circulationValues[0])} 至 ` +
        `${formatPrice(circulationValues[circulationValues.length - 1])}`
    );

    const xAt = (index) =>
      padX + (index * (width - padX * 2)) / (series.length - 1);
    const yAt = (value) =>
      height - padY - ((value - min) / span) * (height - padY * 2);

    const drawSeries = (values, color, lastColor, label) => {
      const points = values.map((value, index) => [
        xAt(index),
        yAt(value),
      ]);
      const polyline = document.createElementNS(svgNS, "polyline");
      polyline.setAttribute(
        "points",
        points
          .map(
            ([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`
          )
          .join(" ")
      );
      polyline.setAttribute("fill", "none");
      polyline.setAttribute("stroke", color);
      polyline.setAttribute("stroke-width", "2");
      polyline.setAttribute("stroke-linejoin", "round");
      polyline.setAttribute("stroke-linecap", "round");
      svg.append(polyline);

      points.forEach(([x, y], index) => {
        const circle = document.createElementNS(svgNS, "circle");
        circle.setAttribute("cx", x.toFixed(1));
        circle.setAttribute("cy", y.toFixed(1));
        circle.setAttribute(
          "r",
          index === points.length - 1 ? "3.2" : "2.2"
        );
        circle.setAttribute(
          "fill",
          index === points.length - 1 ? lastColor : color
        );
        const pointTitle = document.createElementNS(svgNS, "title");
        pointTitle.textContent =
          `${series[index].version_key} ${label} ` +
          `${formatPrice(values[index])}`;
        circle.append(pointTitle);
        svg.append(circle);
      });
    };

    drawSeries(retailValues, "#2563eb", "#1d4ed8", "零售价");
    drawSeries(circulationValues, "#f59e0b", "#b45309", "流通价");
    body.append(svg);

    const legend = document.createElement("div");
    legend.className = "history-legend";
    for (const [color, label] of [
      ["#2563eb", "当月零售价"],
      ["#f59e0b", "当月流通价"],
    ]) {
      const item = document.createElement("span");
      item.className = "history-legend-item";
      const dot = document.createElement("span");
      dot.className = "history-legend-dot";
      dot.style.background = color;
      item.append(dot, document.createTextNode(label));
      legend.append(item);
    }
    body.append(legend);

    const first = series[0];
    const last = series[series.length - 1];
    caption.textContent =
      `${first.version_key} → ${last.version_key} · ` +
      `共 ${series.length} 个月 · 最新零售 ` +
      `${formatPrice(last.market_retail_price)} / 流通 ` +
      `${formatPrice(last.market_circulation_price)}`;
  }

  function buildPriceEditor(item) {
    const box = document.createElement("div");
    box.className = "price-editor";
    const title = document.createElement("div");
    title.className = "price-editor-title";
    title.textContent =
      item.review_status === "缺失" ? "补充缺失价格" : "编辑价格信息";
    const grid = document.createElement("div");
    grid.className = "price-editor-grid";
    const fields = [
      { key: "manufacturer", label: "工业企业", type: "text" },
      { key: "name", label: "卷烟名称", type: "text" },
      { key: "barcode", label: "卷烟条码", type: "text" },
      { key: "price_class", label: "价类细分", type: "text" },
      { key: "is_high_end", label: "高端烟", type: "text" },
      { key: "is_high_price", label: "高价位烟", type: "text" },
      { key: "wholesale_price", label: "批发价", type: "number" },
      { key: "suggested_retail_price", label: "建议零售价", type: "number" },
      { key: "market_retail_price", label: "当月零售价", type: "number" },
      { key: "market_circulation_price", label: "当月流通价", type: "number" },
    ];
    const inputs = {};
    for (const field of fields) {
      const label = document.createElement("label");
      label.className = "price-editor-field";
      const span = document.createElement("span");
      span.textContent = field.label;
      const input = document.createElement("input");
      input.type = field.type;
      if (field.type === "number") {
        input.step = "0.01";
        input.min = "0";
      }
      const value = item[field.key];
      input.value =
        value === null || value === undefined ? "" : String(value);
      inputs[field.key] = input;
      label.append(span, input);
      grid.append(label);
    }
    const error = document.createElement("div");
    error.className = "settings-error hidden";
    const save = document.createElement("button");
    save.type = "button";
    save.className = "btn btn-primary";
    save.textContent = "保存价格";
    save.addEventListener("click", async () => {
      const payload = {};
      for (const field of fields) {
        const raw = inputs[field.key].value.trim();
        if (field.type === "number") {
          payload[field.key] = raw === "" ? null : Number(raw);
        } else {
          payload[field.key] = raw;
        }
      }
      error.classList.add("hidden");
      setLoading(true);
      try {
        await api(`/api/price/records/${item.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        toast("价格信息已保存并同步到商品积分", "success");
        closeDrawer();
        await refreshAfterReview();
      } catch (err) {
        error.textContent = err.message;
        error.classList.remove("hidden");
      } finally {
        setLoading(false);
      }
    });
    box.append(title, grid, error, save);
    return box;
  }

  function buildInnerCodeEditor(item) {
    const box = document.createElement("div");
    box.className = "drawer-box drawer-price-editor";
    const title = document.createElement("h3");
    title.textContent = "维护商品内码";
    const grid = document.createElement("div");
    grid.className = "drawer-price-grid";
    const label = document.createElement("label");
    const span = document.createElement("span");
    span.textContent = "商品内码";
    const input = document.createElement("input");
    input.type = "text";
    input.value = item.inner_code || "";
    input.placeholder = "输入商品内码（留空将标记为异常）";
    label.append(span, input);
    grid.append(label);
    const error = document.createElement("div");
    error.className = "settings-error hidden";
    const save = document.createElement("button");
    save.type = "button";
    save.className = "btn btn-primary";
    save.textContent = "保存内码";
    save.addEventListener("click", async () => {
      error.classList.add("hidden");
      setLoading(true);
      try {
        await api(`/api/products/${item.id}/inner-code`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ inner_code: input.value.trim() }),
        });
        toast("商品内码已保存并同步映射表", "success");
        closeDrawer();
        await refreshAfterReview();
      } catch (err) {
        error.textContent = err.message;
        error.classList.remove("hidden");
      } finally {
        setLoading(false);
      }
    });
    box.append(title, grid, error, save);
    return box;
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

    if (item.review_status === "缺失") {
      title.textContent =
        state.module === "inventory" ? "库存信息缺失" : "价格数据缺失";
      note.textContent =
        state.module === "inventory"
          ? "商品信息中存在该商品，但当前库存版本没有对应的库存记录，总可用数按 0 展示。"
          : "商品信息中存在该商品，但当前采集价格版本没有对应记录，可在上方手动补充价格；保存后将自动同步到商品积分。";
      anomalyBox.classList.add("is-missing");
      anomalyBox.append(title, note);
    } else if (item.review_status === "待审核") {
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
    if (state.module === "product" && Number(item.id) > 0) {
      els.drawerBody.append(buildInnerCodeEditor(item));
    }
    if (state.module === "price" && Number(item.id) > 0) {
      els.drawerBody.append(buildPriceEditor(item));
    }
    if (config().history && (item.code || item.barcode)) {
      els.drawerBody.append(buildHistoryBox(item));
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

  // ---------- add record modal ----------

  let addRecordFieldInputs = [];

  function openAddRecordModal() {
    if (!state.activeVersionId) {
      toast("请先选择一个数据版本", "error", 3600);
      return;
    }
    const cfg = ADD_RECORD_CONFIGS[state.module];
    if (!cfg) {
      toast("当前模块不支持新增数据", "error", 3600);
      return;
    }
    els.recordTitle.textContent = cfg.title;
    els.recordSubtitle.textContent = cfg.subtitle;
    els.recordError.classList.add("hidden");
    els.recordError.textContent = "";
    els.recordFields.replaceChildren();
    addRecordFieldInputs = [];
    for (const field of cfg.fields) {
      const label = document.createElement("label");
      label.className = "record-field";
      const span = document.createElement("span");
      span.textContent = field.label + (field.required ? " *" : "");
      const input = document.createElement("input");
      input.type = field.type === "number" ? "number" : "text";
      if (field.type === "number") {
        input.step = "any";
      }
      if (field.required) {
        input.required = true;
      }
      input.dataset.fieldKey = field.key;
      addRecordFieldInputs.push({ ...field, input });
      label.append(span, input);
      els.recordFields.append(label);
    }
    els.recordOverlay.classList.remove("hidden");
    addRecordFieldInputs[0]?.input.focus();
  }

  function closeRecordModal() {
    els.recordOverlay.classList.add("hidden");
    els.recordFields.replaceChildren();
    addRecordFieldInputs = [];
  }

  async function confirmAddRecord() {
    const cfg = ADD_RECORD_CONFIGS[state.module];
    if (!cfg || !state.activeVersionId) {
      return;
    }
    const payload = {};
    for (const field of addRecordFieldInputs) {
      const raw = field.input.value.trim();
      if (field.required && !raw) {
        els.recordError.textContent = `请填写${field.label}`;
        els.recordError.classList.remove("hidden");
        field.input.focus();
        return;
      }
      if (field.type === "number") {
        payload[field.key] = raw === "" ? null : Number(raw);
      } else {
        payload[field.key] = raw;
      }
    }
    els.recordError.classList.add("hidden");
    setLoading(true);
    try {
      await api(cfg.endpoint(state.activeVersionId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      closeRecordModal();
      toast("数据已新增到当前版本", "success");
      await refreshAfterReview();
    } catch (error) {
      els.recordError.textContent = error.message;
      els.recordError.classList.remove("hidden");
    } finally {
      setLoading(false);
    }
  }

  // ---------- confirm dialogs ----------

  function openConfirm({
    title,
    text,
    confirmLabel = "确认",
    danger = true,
    action,
  }) {
    confirmAction = action;
    els.confirmTitle.textContent = title;
    els.confirmText.textContent = text;
    els.confirmDelete.textContent = confirmLabel;
    els.confirmDelete.className = danger ? "btn btn-danger" : "btn btn-primary";
    els.confirmOverlay.classList.remove("hidden");
    els.confirmDelete.focus();
  }

  function closeConfirm() {
    els.confirmOverlay.classList.add("hidden");
    confirmAction = null;
  }

  async function handleConfirm() {
    const action = confirmAction;
    if (!action) {
      return;
    }
    closeConfirm();
    await action();
  }

  // ---------- delete ----------

  function askDeleteVersion(version) {
    openConfirm({
      title: "删除数据版本",
      text:
        `将删除 ${formatVersion(version.version_key)} 版本的` +
        `全部 ${version.total_rows} 条${config().label}数据，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteVersion(version),
    });
  }

  async function deleteVersion(version) {
    setLoading(true);
    try {
      await api(`${config().apiBase}/versions/${version.id}`, {
        method: "DELETE",
      });
      toast("数据版本已删除", "success");
      if (state.activeVersionId === version.id) {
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

  function openMonthModal(file, info) {
    pendingPriceFile = file;
    els.monthInput.value = info.suggested_month || "";

    const detected = info.detected_month_label;
    els.monthText.textContent = detected
      ? `已从文件名识别到「${detected}」，请确认价格归属年份和月份。` +
        "默认年份按文件修改时间推断，可手动修改。"
      : "未从文件名识别到月份，请手动选择价格归属月份。";

    els.monthSummary.textContent =
      `格式校验通过：${info.total_rows} 条记录 · ` +
      `${info.sku_count} 个 SKU · ` +
      `${info.manufacturer_count} 家工业企业` +
      (info.pending_rows
        ? ` · ${info.pending_rows} 条待审核异常`
        : "");

    const warnings = info.warnings || [];
    if (warnings.length) {
      els.monthWarnings.textContent = warnings.join("；");
      els.monthWarnings.classList.remove("hidden");
    } else {
      els.monthWarnings.textContent = "";
      els.monthWarnings.classList.add("hidden");
    }

    els.monthOverlay.classList.remove("hidden");
    els.monthConfirm.focus();
  }

  function closeMonthModal() {
    els.monthOverlay.classList.add("hidden");
    pendingPriceFile = null;
  }

  function confirmMonthUpload() {
    const file = pendingPriceFile;
    const month = els.monthInput.value;
    if (!file) {
      closeMonthModal();
      return;
    }
    if (!month) {
      toast("请选择价格归属月份", "error", 4000);
      return;
    }
    closeMonthModal();
    doUpload(file, null, month);
  }

  async function inspectPriceFile(file) {
    pendingPriceFile = file;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file, file.name);
    if (file.lastModified) {
      formData.append(
        "file_modified",
        new Date(file.lastModified).toISOString()
      );
    }

    try {
      const info = await api(config().inspectEndpoint, {
        method: "POST",
        body: formData,
      });
      if (state.module !== "price") {
        return;
      }
      openMonthModal(file, info);
    } catch (error) {
      pendingPriceFile = null;
      toast(error.message, "error", 8000);
    } finally {
      setUploading(false);
      els.fileInput.value = "";
    }
  }

  function handleFileSelected(file) {
    if (!file) {
      return;
    }
    const extensions = config().fileExtensions || [".xlsx"];
    const lower = file.name.toLowerCase();
    if (!extensions.some((extension) => lower.endsWith(extension))) {
      toast(
        config().needsMonth
          ? "仅支持 .xls 或 .xlsx 文件"
          : "仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        "error",
        6000
      );
      return;
    }
    if (config().needsMonth) {
      inspectPriceFile(file);
      return;
    }
    if (config().needsDate) {
      openDateModal(file);
      return;
    }
    doUpload(file);
  }

  async function doUpload(file, snapshotDate, priceMonth) {
    const moduleKey = state.module;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file, file.name);
    if (snapshotDate) {
      formData.append("snapshot_date", snapshotDate);
    }
    if (priceMonth) {
      formData.append("price_month", priceMonth);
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
      if (version.product_point_error) {
        toast(
          `价格已导入，但商品积分生成失败：${version.product_point_error}`,
          "error",
          8000
        );
      }
      state.activeVersionId = version.id;
      await loadVersions(version.id);
    } catch (error) {
      toast(error.message, "error", 8000);
    } finally {
      setUploading(false);
      els.fileInput.value = "";
    }
  }

  // ---------- settings / point ranges ----------

  function sameBoundaries(left, right) {
    if (!Array.isArray(left) || !Array.isArray(right)) {
      return false;
    }
    if (left.length !== right.length) {
      return false;
    }
    return left.every((value, index) => value === right[index]);
  }

  function validateBoundaries(boundaries) {
    if (!boundaries.length) {
      return "至少保留一个积分区间";
    }
    if (boundaries.length > 100) {
      return "积分区间数量不能超过 100 个";
    }
    for (const value of boundaries) {
      if (!Number.isInteger(value) || value < 0) {
        return "分界点必须为大于等于 0 的整数";
      }
    }
    if (boundaries[0] !== 0) {
      return "第一个分界点必须为 0";
    }
    for (let index = 1; index < boundaries.length; index += 1) {
      if (boundaries[index] <= boundaries[index - 1]) {
        return "分界点必须严格递增，不能重复";
      }
    }
    return "";
  }

  function readBoundaryInput(input, fallback) {
    const raw = input.value.trim();
    if (!raw) {
      toast("分界点不能为空", "error", 3600);
      input.value = String(fallback);
      return null;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value < 0) {
      toast("分界点必须为大于等于 0 的整数", "error", 4200);
      input.value = String(fallback);
      return null;
    }
    return value;
  }

  function describeBoundaryChanges(before, after) {
    const beforeSet = new Set(before);
    const afterSet = new Set(after);
    const added = after.filter((value) => !beforeSet.has(value));
    const removed = before.filter((value) => !afterSet.has(value));
    const parts = [];
    if (added.length) {
      parts.push(`新增分界点 ${added.join("、")}`);
    }
    if (removed.length) {
      parts.push(`删除分界点 ${removed.join("、")}`);
    }
    return parts.length ? parts.join("；") : "调整分界点";
  }

  function defaultPointRangeStartCycle() {
    const cycles = settingsState.monthCycles || [];
    if (!cycles.length) {
      return "";
    }
    const today = settingsState.today;
    const current = cycles.find(
      (cycle) => cycle.period_start <= today && today <= cycle.period_end
    );
    if (current) {
      return String(current.id);
    }
    const upcoming = cycles.find((cycle) => cycle.period_end >= today);
    if (upcoming) {
      return String(upcoming.id);
    }
    return String(cycles[cycles.length - 1].id);
  }

  function renderPointRangeStartHint() {
    const select = els.pointRangeStartCycle;
    const hint = els.pointRangeStartHint;
    if (!select || !hint) {
      return;
    }
    const cycles = settingsState.monthCycles || [];
    if (!cycles.length) {
      hint.textContent =
        "尚未创建月度大版本；保存方案后不会自动绑定，请先在版本中心创建月度大版本。";
      return;
    }
    if (!select.value) {
      hint.textContent =
        "仅保存积分区间方案，不改变任何月度大版本的引用；积分测算仍使用原方案。";
      return;
    }
    const index = cycles.findIndex(
      (cycle) => String(cycle.id) === String(select.value)
    );
    const selected = cycles[index];
    const affected = cycles.length - index;
    hint.textContent =
      `保存后，「${selected.label}」及之后共 ${affected} 个月度大版本将使用新方案，` +
      "此前版本保持不变；积分测算同步使用新方案。";
  }

  function renderPointRangeStartCycle() {
    const select = els.pointRangeStartCycle;
    if (!select) {
      return;
    }
    const cycles = settingsState.monthCycles || [];
    select.replaceChildren();
    select.append(new Option("暂不指定（仅保存方案）", ""));
    for (const cycle of cycles) {
      const currentPlan = cycle.point_range_plan_date
        ? ` · 当前 ${cycle.point_range_plan_date}`
        : "";
      select.append(
        new Option(
          `${cycle.label}（${cycle.period_start} ~ ${cycle.period_end}）${currentPlan}`,
          String(cycle.id)
        )
      );
    }
    const preferred = String(settingsState.startCycleId || "");
    if (
      preferred &&
      cycles.some((cycle) => String(cycle.id) === preferred)
    ) {
      select.value = preferred;
    } else {
      select.value = defaultPointRangeStartCycle();
    }
    settingsState.startCycleId = select.value;
    renderPointRangeStartHint();
  }

  function renderPointRangeDialogHint() {
    const select = els.pointRangeDialogCycle;
    const hint = els.pointRangeDialogHint;
    if (!select || !hint) {
      return;
    }
    const cycles = settingsState.monthCycles || [];
    if (!cycles.length) {
      hint.textContent =
        "尚未创建月度大版本；保存后不会绑定，请先在版本中心创建月度大版本。";
      return;
    }
    if (!select.value) {
      hint.textContent =
        "不指定生效大版本：仅保存方案，积分测算继续使用原方案。";
      return;
    }
    const index = cycles.findIndex(
      (cycle) => String(cycle.id) === String(select.value)
    );
    const selected = cycles[index];
    hint.textContent =
      `从「${selected.label}」起及之后共 ${cycles.length - index} 个月度大版本将使用该方案，` +
      "此前版本保持不变；积分测算同步使用新方案。";
  }

  function fillPointRangeDialogCycles() {
    const select = els.pointRangeDialogCycle;
    if (!select) {
      return;
    }
    const cycles = settingsState.monthCycles || [];
    select.replaceChildren();
    select.append(new Option("仅保存方案，不指定生效大版本", ""));
    for (const cycle of cycles) {
      const currentPlan = cycle.point_range_plan_date
        ? ` · 当前 ${cycle.point_range_plan_date}`
        : "";
      select.append(
        new Option(
          `${cycle.label}（${cycle.period_start} ~ ${cycle.period_end}）${currentPlan}`,
          String(cycle.id)
        )
      );
    }
    const preferred = String(
      settingsState.startCycleId || defaultPointRangeStartCycle()
    );
    if (
      preferred &&
      cycles.some((cycle) => String(cycle.id) === preferred)
    ) {
      select.value = preferred;
    } else {
      select.value = "";
    }
    renderPointRangeDialogHint();
  }

  function closePointRangeDialog() {
    els.pointRangeOverlay.classList.add("hidden");
  }

  function confirmPointRangeDialog() {
    settingsState.startCycleId = els.pointRangeDialogCycle.value;
    if (els.pointRangeStartCycle) {
      els.pointRangeStartCycle.value = settingsState.startCycleId;
      renderPointRangeStartHint();
    }
    closePointRangeDialog();
    savePointRanges();
  }

  function renderPointRangeMeta() {
    const current = settingsState.current;
    if (!current) {
      els.pointRangeCurrent.textContent = "当前方案：—";
      return;
    }
    const tags = [current.plan_date];
    if (current.plan_date === settingsState.today) {
      tags.push("今天");
    }
    if (current.plan_date === settingsState.defaultPlanDate) {
      tags.push("默认");
    }
    els.pointRangeCurrent.textContent =
      `当前方案：${tags.join(" · ")} · 共 ${current.segment_count} 段 · ` +
      "按当前可用积分划分";
  }

  function renderPointRangeTable() {
    els.pointRangeBody.replaceChildren();
    const draft = settingsState.draft;

    draft.forEach((lower, index) => {
      const tr = document.createElement("tr");

      const seqCell = document.createElement("td");
      seqCell.className = "settings-seq";
      seqCell.textContent = String(index + 1);
      tr.append(seqCell);

      const lowerCell = document.createElement("td");
      const lowerInput = document.createElement("input");
      lowerInput.type = "number";
      lowerInput.min = "0";
      lowerInput.step = "1";
      lowerInput.value = String(lower);
      lowerInput.disabled = index === 0 || settingsState.saving;
      lowerInput.setAttribute("aria-label", `第 ${index + 1} 区间下限`);
      lowerInput.addEventListener("change", () => {
        const value = readBoundaryInput(lowerInput, settingsState.draft[index]);
        if (value === null) {
          return;
        }
        settingsState.draft[index] = value;
        settingsState.draft.sort((left, right) => left - right);
        renderPointRangeTable();
        updatePointRangeState();
      });
      lowerCell.append(lowerInput);
      tr.append(lowerCell);

      const upperCell = document.createElement("td");
      const upperInput = document.createElement("input");
      upperInput.type = "number";
      upperInput.min = "0";
      upperInput.step = "1";
      const upper =
        index + 1 < draft.length ? draft[index + 1] : null;
      if (upper === null) {
        upperInput.value = "";
        upperInput.placeholder = "不限";
        upperInput.disabled = true;
      } else {
        upperInput.value = String(upper);
        upperInput.disabled = settingsState.saving;
        upperInput.addEventListener("change", () => {
          const value = readBoundaryInput(
            upperInput,
            settingsState.draft[index + 1]
          );
          if (value === null) {
            return;
          }
          settingsState.draft[index + 1] = value;
          settingsState.draft.sort((left, right) => left - right);
          renderPointRangeTable();
          updatePointRangeState();
        });
      }
      upperInput.setAttribute("aria-label", `第 ${index + 1} 区间上限`);
      upperCell.append(upperInput);
      tr.append(upperCell);

      const actionCell = document.createElement("td");
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "btn btn-ghost btn-small";
      deleteButton.textContent = "删除";
      deleteButton.disabled =
        index === 0 || draft.length <= 1 || settingsState.saving;
      deleteButton.title =
        index === 0
          ? "首段下限固定为 0，不能删除首段"
          : "删除后与相邻区间合并";
      deleteButton.addEventListener("click", () => {
        settingsState.draft.splice(index, 1);
        renderPointRangeTable();
        updatePointRangeState();
      });
      actionCell.append(deleteButton);
      tr.append(actionCell);

      els.pointRangeBody.append(tr);
    });
  }

  function renderPointRangeHistory() {
    const versions = settingsState.versions || [];
    els.pointRangeHistoryCount.textContent = String(versions.length);
    els.pointRangeHistory.replaceChildren();

    if (!versions.length) {
      const empty = document.createElement("div");
      empty.className = "settings-history-meta";
      empty.textContent = "暂无方案版本";
      els.pointRangeHistory.append(empty);
      return;
    }

    const currentId = settingsState.current?.id;
    for (const version of versions) {
      const item = document.createElement("div");
      item.className = "settings-history-item";
      if (version.id === currentId) {
        item.classList.add("active");
      }
      item.title = (version.ranges || [])
        .map((range) =>
          range.upper === null
            ? `≥${range.lower}`
            : `[${range.lower}, ${range.upper})`
        )
        .join("  ");

      const date = document.createElement("div");
      date.className = "settings-history-date";
      date.append(document.createTextNode(version.plan_date));
      if (version.is_today) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "今天";
        date.append(chip);
      }
      if (version.plan_date === settingsState.defaultPlanDate) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "默认";
        date.append(chip);
      }

      const meta = document.createElement("div");
      meta.className = "settings-history-meta";
      const saveText =
        version.revision > 1
          ? `第 ${version.revision} 次保存`
          : "首次保存";
      meta.textContent =
        `${version.segment_count} 段 · ${saveText} · ` +
        `更新于 ${version.updated_at}`;

      item.append(date, meta);
      const applied = version.applied_cycles || [];
      if (applied.length) {
        const appliedMeta = document.createElement("div");
        appliedMeta.className = "settings-history-meta";
        appliedMeta.textContent =
          "已应用到：" + applied.map((cycle) => cycle.label).join("、");
        item.append(appliedMeta);
      }
      els.pointRangeHistory.append(item);
    }
  }

  function pointRangeApplyPending() {
    const current = settingsState.current;
    if (!current || !settingsState.startCycleId) {
      return false;
    }
    const cycles = settingsState.monthCycles || [];
    const index = cycles.findIndex(
      (cycle) => String(cycle.id) === String(settingsState.startCycleId)
    );
    if (index < 0) {
      return false;
    }
    return cycles
      .slice(index)
      .some(
        (cycle) => Number(cycle.point_range_version_id) !== Number(current.id)
      );
  }

  function updatePointRangeState() {
    const current = settingsState.current;
    const dirty = current
      ? !sameBoundaries(settingsState.draft, current.boundaries)
      : true;
    const applyPending = pointRangeApplyPending();
    const error = validateBoundaries(settingsState.draft);
    settingsState.error = error;

    const canSave =
      settingsState.loaded &&
      Boolean(current) &&
      (dirty || applyPending) &&
      !error &&
      !settingsState.saving;
    els.pointRangeSave.disabled = !canSave;
    els.pointRangeReset.disabled =
      !current || !dirty || settingsState.saving;
    els.pointRangeAdd.disabled =
      settingsState.saving || settingsState.draft.length >= 100;
    els.pointRangeNewValue.disabled = els.pointRangeAdd.disabled;

    els.pointRangeError.textContent = error;
    els.pointRangeError.classList.toggle("hidden", !error);

    if (!settingsState.loaded || !current) {
      els.pointRangeStatus.textContent = "方案尚未加载";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = "方案尚未加载";
      return;
    }

    if (error) {
      els.pointRangeStatus.textContent = "存在校验错误";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = error;
    } else if (!dirty && !applyPending) {
      els.pointRangeStatus.textContent = "与当前方案一致，无需保存";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = "与当前方案一致，无需保存";
    } else if (!dirty && applyPending) {
      els.pointRangeStatus.textContent = "待应用到所选月度大版本";
      els.pointRangeStatus.classList.add("is-dirty");
      els.pointRangeSave.title = "将当前方案应用到所选的生效起始大版本";
    } else {
      els.pointRangeStatus.textContent = "有未保存的修改";
      els.pointRangeStatus.classList.add("is-dirty");
      els.pointRangeSave.title = `保存为 ${settingsState.today} 方案`;
    }
  }

  async function loadPointRanges() {
    settingsState.loaded = false;
    setLoading(true);
    try {
      const data = await api("/api/settings/point-ranges");
      settingsState.today = data.today;
      settingsState.defaultPlanDate = data.default_plan_date;
      settingsState.current = data.current;
      settingsState.versions = data.versions || [];
      settingsState.monthCycles = data.month_cycles || [];
      settingsState.draft = data.current
        ? data.current.boundaries.slice()
        : [];
      settingsState.error = "";
      settingsState.loaded = true;
    } catch (error) {
      toast(`无法读取积分区间方案：${error.message}`, "error", 6000);
      settingsState.current = null;
      settingsState.versions = [];
      settingsState.monthCycles = [];
      settingsState.draft = [];
    } finally {
      els.pointRangeNewValue.value = "";
      renderPointRangeTable();
      renderPointRangeMeta();
      renderPointRangeStartCycle();
      renderPointRangeHistory();
      updatePointRangeState();
      setLoading(false);
    }
  }

  function settingsHasUnsavedChanges() {
    if (!settingsState.active) {
      return false;
    }
    const pointRangeDirty =
      Boolean(settingsState.loaded && settingsState.current) &&
      !sameBoundaries(
        settingsState.draft,
        settingsState.current.boundaries
      );
    return pointRangeDirty || formulaIsDirty();
  }

  function switchSettingsSection(section) {
    if (
      settingsState.section === "point-formula" &&
      section !== "point-formula" &&
      formulaIsDirty()
    ) {
      const selected = formulaState.schemes.find(
        (scheme) => scheme.id === formulaState.selectedId
      );
      openConfirm({
        title: "放弃未保存的公式修改？",
        text: "切换设置分类将丢失当前积分公式的未保存修改。",
        confirmLabel: "放弃修改",
        danger: true,
        action: () => {
          if (selected) {
            formulaState.draft = cloneFormulaScheme(selected);
            formulaState.baseline = formulaComparable(formulaState.draft);
          }
          switchSettingsSection(section);
        },
      });
      return;
    }
    if (
      settingsState.active &&
      settingsState.section !== section
    ) {
      pushNavHistory({
        key: `settings:${section}`,
        module: "settings",
        section,
      });
    }
    settingsState.section = section;
    for (const button of els.settingsNavItems) {
      const active = button.dataset.settingsSection === section;
      button.classList.toggle("active", active);
      if (active) {
        button.setAttribute("aria-current", "page");
      } else {
        button.removeAttribute("aria-current");
      }
    }
    els.calendarPane.classList.toggle("hidden", section !== "calendar");
    els.pointRangePane.classList.toggle("hidden", section !== "point-range");
    els.pointFormulaPane.classList.toggle(
      "hidden",
      section !== "point-formula"
    );
    if (section === "calendar") {
      els.versionMeta.textContent =
        "访销日历 · 提前设定月度/周度周期 · 版本中心只负责浏览与跳转";
      loadCalendar();
    } else if (section === "point-formula") {
      els.versionMeta.textContent =
        "积分公式配置 · 保存后仅影响后续新生成的积分版本 · 历史版本保持原公式";
      if (!formulaState.loaded) {
        loadPointFormulas();
      } else if (formulaState.draft) {
        renderFormulaEditor();
      }
    } else {
      els.versionMeta.textContent =
        "积分区间配置 · 按当前可用积分划分 · 保存时可指定生效起始月度大版本";
      if (!settingsState.loaded) {
        loadPointRanges();
      } else {
        renderPointRangeTable();
        renderPointRangeMeta();
        updatePointRangeState();
      }
    }
    renderNavTrail();
  }

  async function loadCalendar() {
    if (!calendarState.year) {
      const now = new Date();
      calendarState.year = now.getFullYear();
      calendarState.month = now.getMonth() + 1;
    }
    const start = `${calendarState.year}-${String(
      calendarState.month
    ).padStart(2, "0")}-01`;
    const end = monthEnd(start);
    calendarState.loading = true;
    try {
      const [data, ranges] = await Promise.all([
        api(
          `/api/version-center/calendar?start=${start}&end=${end}`
        ),
        api("/api/settings/point-ranges").catch(() => null),
      ]);
      calendarState.data = data;
      if (ranges) {
        calendarState.pointRanges = ranges.versions || [];
      }
      renderCalendar();
    } catch (error) {
      toast(`无法读取访销日历：${error.message}`, "error", 6000);
    } finally {
      calendarState.loading = false;
    }
  }

  function renderCalendar() {
    const year = calendarState.year;
    const month = calendarState.month;
    els.calendarTitle.textContent = `${year}年${month}月`;
    els.calendarGrid.replaceChildren();

    const weekdays = ["一", "二", "三", "四", "五", "六", "日"];
    for (const name of weekdays) {
      const cell = document.createElement("div");
      cell.className = "calendar-weekday";
      cell.textContent = name;
      els.calendarGrid.append(cell);
    }

    const first = new Date(year, month - 1, 1);
    const leading = (first.getDay() + 6) % 7;
    const daysInMonth = new Date(year, month, 0).getDate();
    const cycles = calendarState.data?.cycles || [];
    const monthCycles = cycles.filter((item) => item.level === "month");
    const weekCycles = cycles
      .filter((item) => item.level === "week")
      .sort((left, right) =>
        left.period_start.localeCompare(right.period_start)
      );
    const weeks = weekCycles.map((week) => {
      const start = new Date(`${week.period_start}T00:00:00`);
      const dayIndex = Math.floor(start.getTime() / 86400000);
      return {
        ...week,
        tone: ((dayIndex % 8) + 8) % 8,
      };
    });
    const lastOfMonth = `${year}-${String(month).padStart(2, "0")}-${String(
      daysInMonth
    ).padStart(2, "0")}`;

    for (let index = 0; index < leading; index += 1) {
      const cell = document.createElement("div");
      cell.className = "calendar-day is-empty";
      els.calendarGrid.append(cell);
    }

    for (let day = 1; day <= daysInMonth; day += 1) {
      const dateText = `${year}-${String(month).padStart(2, "0")}-${String(
        day
      ).padStart(2, "0")}`;
      const cell = document.createElement("div");
      cell.className = "calendar-day";
      const number = document.createElement("span");
      number.className = "calendar-day-number";
      number.textContent = String(day);
      cell.append(number);

      const monthCycle = monthCycles.find(
        (item) => item.period_start <= dateText && item.period_end >= dateText
      );
      if (monthCycle) {
        cell.classList.add("in-month-cycle");
      }
      const firstOfMonth = `${year}-${String(month).padStart(2, "0")}-01`;
      if (
        monthCycle &&
        dateText ===
          (monthCycle.period_start < firstOfMonth
            ? firstOfMonth
            : monthCycle.period_start)
      ) {
        const tag = document.createElement("button");
        tag.type = "button";
        tag.className = "calendar-month-tag";
        tag.textContent = monthCycle.label;
        tag.title = `${monthCycle.label}（${monthCycle.period_start} ~ ${monthCycle.period_end}）`;
        tag.addEventListener("click", (event) => {
          event.stopPropagation();
          selectCalendarCycle(monthCycle.id);
        });
        cell.append(tag);
      }

      const todays = weeks.filter(
        (item) => item.period_start <= dateText && item.period_end >= dateText
      );
      for (const week of todays) {
        const visibleStart =
          week.period_start < firstOfMonth ? firstOfMonth : week.period_start;
        const visibleEnd =
          week.period_end > lastOfMonth ? lastOfMonth : week.period_end;
        cell.classList.add(`week-tone-${week.tone}`);
        if (dateText === visibleStart) {
          cell.classList.add("week-start");
        }
        if (dateText === visibleEnd) {
          cell.classList.add("week-end");
        }
        if (dateText !== visibleStart) {
          continue;
        }
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "calendar-week-chip";
        if (week.id === calendarState.selectedId) {
          chip.classList.add("is-active");
        }
        chip.title = `${week.label}（${week.period_start} ~ ${week.period_end}）`;
        const dot = document.createElement("i");
        dot.className = `calendar-week-status is-${week.status || "empty"}`;
        const text = document.createElement("span");
        text.textContent = week.label;
        chip.append(dot, text);
        chip.addEventListener("click", (event) => {
          event.stopPropagation();
          selectCalendarCycle(week.id);
        });
        cell.append(chip);
      }

      cell.addEventListener("click", () => {
        calendarState.selectedId = null;
        openCycleModal("week", { presetDate: dateText });
      });
      els.calendarGrid.append(cell);
    }

    const totalCells = leading + daysInMonth;
    const trailing = (7 - (totalCells % 7)) % 7;
    for (let index = 0; index < trailing; index += 1) {
      const cell = document.createElement("div");
      cell.className = "calendar-day is-empty";
      els.calendarGrid.append(cell);
    }

    renderCalendarWeekLegend(weeks);
  }

  function selectCalendarCycle(cycleId) {
    const cycle = (calendarState.data?.cycles || []).find(
      (item) => item.id === cycleId
    );
    if (!cycle) {
      return;
    }
    calendarState.selectedId = cycleId;
    renderCalendar();
    openCycleModal(cycle.level, { cycle });
  }

  function renderCalendarWeekLegend(weekCycles) {
    els.calendarWeekLegend.replaceChildren();
    els.calendarWeekLegend.classList.toggle("hidden", !weekCycles.length);
    if (!weekCycles.length) {
      return;
    }
    for (const week of weekCycles) {
      const item = document.createElement("button");
      item.type = "button";
      item.className = `calendar-week-legend-item week-tone-${week.tone}`;
      item.title = `${week.label}（${week.period_start} ~ ${week.period_end}）`;
      const dot = document.createElement("i");
      dot.className = `calendar-week-legend-dot is-${week.status || "empty"}`;
      const text = document.createElement("span");
      text.textContent = week.label;
      item.append(dot, text);
      item.addEventListener("click", () => selectCalendarCycle(week.id));
      els.calendarWeekLegend.append(item);
    }
  }

  async function enterSettings(section = "calendar") {
    if (settingsState.active) {
      switchSettingsSection(section);
      return;
    }
    pushNavHistory({
      key: `settings:${section}`,
      module: "settings",
      section,
    });
    const targetSection = section;
    settingsState.section = targetSection;
    settingsState.active = true;
    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();

    els.settingsView.classList.remove("hidden");
    els.centerView.classList.add("hidden");
    els.pointsView.classList.add("hidden");
    els.estimateView.classList.add("hidden");
    els.summaryCards.classList.add("hidden");
    els.reasonBar.classList.add("hidden");
    els.dataToolbar.classList.add("hidden");
    els.tablePanel.classList.add("hidden");
    els.exportBtn.classList.add("hidden");
    els.uploadTrigger.classList.add("hidden");
    els.versionSection.classList.add("hidden");
    els.settingsButton.classList.add("active");

    els.versionTitle.textContent = "系统设置";
    document.title = "系统设置 · 数据管理";

    switchSettingsSection(section);
    renderNavTrail();
  }

  function exitSettings() {
    if (!settingsState.active) {
      return;
    }
    settingsState.active = false;

    if (formulaState.draft) {
      const selected = formulaState.schemes.find(
        (scheme) => scheme.id === formulaState.selectedId
      );
      if (selected) {
        formulaState.draft = cloneFormulaScheme(selected);
        formulaState.baseline = formulaComparable(formulaState.draft);
      }
    }

    els.settingsView.classList.add("hidden");
    const isPoints = state.module === "points";
    const isCenter = state.module === "center";
    const isEstimate = state.module === "estimate";
    els.centerView.classList.toggle("hidden", !isCenter);
    els.pointsView.classList.toggle("hidden", !isPoints);
    els.estimateView.classList.toggle("hidden", !isEstimate);
    els.summaryCards.classList.toggle("hidden", isPoints || isCenter || isEstimate);
    els.dataToolbar.classList.toggle("hidden", isPoints || isCenter || isEstimate);
    els.tablePanel.classList.toggle("hidden", isPoints || isCenter || isEstimate);
    els.exportBtn.classList.toggle("hidden", isCenter || isEstimate);
    els.uploadTrigger.classList.toggle("hidden", isPoints || isCenter || isEstimate);
    els.batchBar.classList.toggle(
      "hidden",
      isPoints || isCenter || isEstimate || state.selection.size === 0
    );
    els.versionSection.classList.toggle("hidden", isCenter || isEstimate);
    els.settingsButton.classList.remove("active");

    if (isCenter) {
      els.versionTitle.textContent = "版本中心";
      els.versionMeta.textContent =
        "周期在「系统设置 · 访销日历」中设定 · 这里负责更新数据、显示异常与跳转浏览";
      document.title = "版本中心 · 数据管理";
      renderNavTrail();
      return;
    }

    if (isEstimate) {
      els.versionTitle.textContent = "积分测算";
      els.versionMeta.textContent = "按激励商品优先级与积分段上限测算客户积分兑换与货源消耗";
      document.title = "积分测算 · 数据管理";
      if (estimateState.detail) {
        renderEstimateHeader(); renderEstimateSummary(); renderEstimateProducts();
        renderEstimateMatrix(); renderEstimateNotice(); renderEstimateTab();
        updateEstimateControls();
      }
      renderNavTrail();
      return;
    }

    if (isPoints && pointsState.tab === "incentive" && incentiveState.detail) {
      updateIncentiveHeader();
      updateIncentiveSummary();
      updateIncentiveControls();
      renderIncentiveNotice();
    } else if (isPoints && pointsState.detail) {
      updatePointsHeader();
      updatePointsSummary();
      updatePointsControls();
      renderPointsNotice();
    } else if (state.summary) {
      renderSummary(state.summary);
      updateHeader(state.summary);
    } else {
      els.versionTitle.textContent = "数据管理";
      els.versionMeta.textContent =
        `${config().label} · 上传或选择一个数据版本开始查看`;
      els.reasonBar.classList.add("hidden");
      els.reasonBar.replaceChildren();
    }
    document.title = `${config().label} · 数据管理`;
    renderNavTrail();
  }

  function askSavePointRanges() {
    if (els.pointRangeSave.disabled || !settingsState.current) {
      return;
    }
    const error = validateBoundaries(settingsState.draft);
    if (error) {
      toast(error, "error", 4200);
      return;
    }
    const dirty = !sameBoundaries(
      settingsState.current.boundaries,
      settingsState.draft
    );
    if (!dirty && !pointRangeApplyPending()) {
      return;
    }

    const current = settingsState.current;
    const existsToday = current.plan_date === settingsState.today;
    const parts = [
      `方案日期：${settingsState.today}（今天）`,
      `区间数量：${settingsState.draft.length} 段`,
      `当前方案：${current.plan_date}`,
      dirty
        ? describeBoundaryChanges(current.boundaries, settingsState.draft)
        : "区间未变化，仅将当前方案进行应用",
      ...(dirty
        ? [
            existsToday
              ? "今天已有方案版本，本次保存将覆盖该版本"
              : "本次将创建今天的新方案版本",
          ]
        : []),
    ];

    els.pointRangeDialogTitle.textContent = dirty
      ? "保存积分区间方案"
      : "应用积分区间方案";
    els.pointRangeDialogText.textContent = `${parts.join("；")}。`;
    els.pointRangeDialogConfirm.textContent = dirty ? "确认保存" : "确认应用";
    fillPointRangeDialogCycles();
    els.pointRangeOverlay.classList.remove("hidden");
    els.pointRangeDialogCycle.focus();
  }

  async function savePointRanges() {
    if (settingsState.saving || !settingsState.current) {
      return;
    }
    const dirty = !sameBoundaries(
      settingsState.current.boundaries,
      settingsState.draft
    );
    settingsState.saving = true;
    renderPointRangeTable();
    updatePointRangeState();
    setLoading(true);

    const startCycleId = settingsState.startCycleId
      ? Number(settingsState.startCycleId)
      : null;
    const startCycle = (settingsState.monthCycles || []).find(
      (cycle) => String(cycle.id) === String(settingsState.startCycleId)
    );
    try {
      const saved = await api("/api/settings/point-ranges/versions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          boundaries: settingsState.draft,
          base_version_id: settingsState.current.id,
          base_revision: settingsState.current.revision,
          start_cycle_id: startCycleId,
        }),
      });
      toast(
        `积分区间方案${dirty ? "已保存" : "已应用"}：${saved.plan_date}` +
          (startCycle
            ? `，已应用到「${startCycle.label}」及之后月度大版本`
            : ""),
        "success",
        5200
      );
      await loadPointRanges();
    } catch (error) {
      const message = error.message || "保存失败";
      if (message.includes("一致") || message.includes("更新")) {
        toast(message, message.includes("一致") ? "success" : "error", 6000);
        await loadPointRanges();
      } else {
        toast(message, "error", 6000);
      }
    } finally {
      settingsState.saving = false;
      setLoading(false);
      renderPointRangeTable();
      updatePointRangeState();
    }
  }

  function resetPointRanges() {
    if (!settingsState.current || settingsState.saving) {
      return;
    }
    if (!settingsHasUnsavedChanges()) {
      return;
    }
    settingsState.draft = settingsState.current.boundaries.slice();
    settingsState.error = "";
    els.pointRangeNewValue.value = "";
    renderPointRangeTable();
    updatePointRangeState();
    toast("已恢复到当前方案", "success", 2600);
  }

  function addPointRange() {
    if (settingsState.saving) {
      return;
    }
    const raw = els.pointRangeNewValue.value.trim();
    if (!raw) {
      toast("请输入新的分界点", "error", 3600);
      return;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value <= 0) {
      toast("分界点必须为大于 0 的整数", "error", 4200);
      return;
    }
    if (settingsState.draft.includes(value)) {
      toast("该分界点已存在，请勿重复添加", "error", 4200);
      return;
    }
    if (settingsState.draft.length >= 100) {
      toast("积分区间数量不能超过 100 个", "error", 4200);
      return;
    }
    settingsState.draft.push(value);
    settingsState.draft.sort((left, right) => left - right);
    els.pointRangeNewValue.value = "";
    renderPointRangeTable();
    updatePointRangeState();
    toast(`已新增分界点 ${value}，保存后生效`, "success", 3000);
  }

  // ---------- point formulas ----------

  const FORMULA_FIELD_KEYS = [
    "nurture_loss_formula",
    "nurture_base_formula",
    "nurture_estimated_manual_formula",
    "nurture_estimated_class_formula",
    "incentive_spread_formula",
    "incentive_estimated_formula",
  ];

  const FORMULA_ROUNDING_KEYS = FORMULA_FIELD_KEYS.map((key) =>
    key.replace(/_formula$/, "_rounding")
  );

  const FORMULA_GROUPS = [
    {
      title: "培育商品积分",
      keys: FORMULA_FIELD_KEYS.slice(0, 4),
    },
    {
      title: "激励商品积分",
      keys: FORMULA_FIELD_KEYS.slice(4),
    },
  ];

  const FORMULA_OPERATORS = [
    { label: "+", token: " + " },
    { label: "−", token: " - " },
    { label: "×", token: " * " },
    { label: "÷", token: " / " },
    { label: "(", token: "(" },
    { label: ")", token: ")" },
  ];

  function formulaPriceClassDefs() {
    const metadata = formulaState.metadata?.price_classes || [];
    if (metadata.length) {
      return metadata;
    }
    const keys = Object.keys(
      formulaState.draft?.price_class_points || {}
    );
    return keys.map((key) => ({ key, label: key, default: 0 }));
  }

  function normalizeFormulaClassPoints(source) {
    const result = {};
    for (const item of formulaPriceClassDefs()) {
      const raw = source ? source[item.key] : item.default;
      const number = Number(raw);
      result[item.key] =
        Number.isFinite(number) ? number : Number(item.default || 0);
    }
    return result;
  }

  function formulaSchemePayload(draft) {
    const payload = {
      name: String(draft.name || "").trim(),
      margin_rate: Number(draft.margin_rate || 0),
      consumption_rate: Number(draft.consumption_rate || 0),
      price_class_points: normalizeFormulaClassPoints(
        draft.price_class_points
      ),
    };
    for (const key of FORMULA_FIELD_KEYS) {
      payload[key] = String(draft[key] || "").trim();
    }
    for (const key of FORMULA_ROUNDING_KEYS) {
      payload[key] = String(draft[key] || "").trim();
    }
    return payload;
  }

  function cloneFormulaScheme(scheme) {
    const data = {
      id: scheme?.id ?? null,
      name: scheme?.name || "",
      margin_rate: Number(scheme?.margin_rate || 0),
      consumption_rate: Number(scheme?.consumption_rate || 0),
      price_class_points: normalizeFormulaClassPoints(
        scheme?.price_class_points
      ),
      revision: Number(scheme?.revision || 1),
    };
    for (const key of FORMULA_FIELD_KEYS) {
      data[key] = String(scheme?.[key] || "");
    }
    for (const key of FORMULA_ROUNDING_KEYS) {
      data[key] = String(scheme?.[key] || "");
    }
    return data;
  }

  function formulaComparable(draft) {
    if (!draft) {
      return "";
    }
    return JSON.stringify(formulaSchemePayload(draft));
  }

  function formulaIsDirty() {
    return Boolean(
      formulaState.draft &&
        formulaState.baseline &&
        formulaComparable(formulaState.draft) !== formulaState.baseline
    );
  }

  function activeFormulaScheme() {
    return (
      formulaState.schemes.find(
        (scheme) => scheme.id === formulaState.activeId
      ) || null
    );
  }

  function formulaValidationError() {
    const draft = formulaState.draft;
    if (!draft) {
      return "方案尚未加载";
    }
    if (!String(draft.name || "").trim()) {
      return "方案名称不能为空";
    }
    const margin = Number(draft.margin_rate);
    const consumption = Number(draft.consumption_rate);
    if (!Number.isFinite(margin) || margin < 0) {
      return "盈利率必须为非负数字";
    }
    if (!Number.isFinite(consumption) || consumption < 0) {
      return "消耗率必须为非负数字";
    }
    for (const item of formulaPriceClassDefs()) {
      const value = draft.price_class_points?.[item.key];
      if (
        value === null ||
        value === undefined ||
        value === "" ||
        !Number.isInteger(Number(value)) ||
        Number(value) < 0
      ) {
        return `${item.label}基础分必须为非负整数`;
      }
    }
    for (const key of FORMULA_FIELD_KEYS) {
      if (!String(draft[key] || "").trim()) {
        const label =
          formulaState.metadata?.formula_fields?.find(
            (field) => field.key === key
          )?.label || key;
        return `${label}公式不能为空`;
      }
    }
    return "";
  }

  function updateFormulaState() {
    const dirty = formulaIsDirty();
    const error = formulaValidationError();
    formulaState.error = error === "方案尚未加载" ? "" : error;

    els.formulaError.textContent = formulaState.error;
    els.formulaError.classList.toggle("hidden", !formulaState.error);

    const canSave = Boolean(
      formulaState.loaded &&
        formulaState.draft &&
        dirty &&
        !error &&
        !formulaState.saving
    );
    els.formulaSave.disabled = !canSave;
    els.formulaNew.disabled = formulaState.saving;
    els.formulaDuplicate.disabled =
      formulaState.saving || !formulaState.draft;
    els.formulaActivate.disabled =
      formulaState.saving ||
      !formulaState.selectedId ||
      formulaState.selectedId === formulaState.activeId;
    els.formulaDelete.disabled =
      formulaState.saving ||
      !formulaState.selectedId ||
      formulaState.selectedId === formulaState.activeId ||
      formulaState.schemes.length <= 1;

    if (!formulaState.loaded || !formulaState.draft) {
      els.formulaStatus.textContent = "方案尚未加载";
      els.formulaStatus.classList.remove("is-dirty");
      return;
    }
    if (error) {
      els.formulaStatus.textContent = "存在校验错误";
      els.formulaStatus.classList.remove("is-dirty");
    } else if (!dirty) {
      els.formulaStatus.textContent = "与当前版本一致";
      els.formulaStatus.classList.remove("is-dirty");
    } else {
      els.formulaStatus.textContent = "有未保存的修改";
      els.formulaStatus.classList.add("is-dirty");
    }
  }

  function formatRatePercent(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) {
      return "—";
    }
    return `${(number * 100).toFixed(2).replace(/\.?0+$/, "")}%`;
  }

  function renderFormulaSchemeList() {
    els.formulaSchemeList.replaceChildren();
    if (!formulaState.schemes.length) {
      const empty = document.createElement("div");
      empty.className = "settings-history-meta";
      empty.textContent = "暂无方案";
      els.formulaSchemeList.append(empty);
      return;
    }

    for (const scheme of formulaState.schemes) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "formula-scheme-item";
      if (scheme.id === formulaState.selectedId) {
        button.classList.add("is-selected");
      }

      const name = document.createElement("span");
      name.className = "formula-scheme-item-name";
      name.append(document.createTextNode(scheme.name));
      if (scheme.id === formulaState.activeId) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "启用中";
        name.append(chip);
      }

      const meta = document.createElement("span");
      meta.className = "formula-scheme-item-meta";
      meta.textContent =
        `第 ${scheme.revision} 版 · 盈利率 ` +
        `${formatRatePercent(scheme.margin_rate)} · 消耗率 ` +
        `${formatRatePercent(scheme.consumption_rate)}`;

      button.append(name, meta);
      button.addEventListener("click", () => selectFormulaScheme(scheme.id));
      els.formulaSchemeList.append(button);
    }
  }

  function escapeFormulaPattern(text) {
    return String(text).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function formulaMetadataMaps() {
    const variables = (formulaState.metadata?.variables || []).map(
      (item) => ({ internal: item.name, display: item.label })
    );
    const functions = (formulaState.metadata?.functions || []).map(
      (item) => ({ internal: item.name, display: item.label })
    );
    return { variables, functions };
  }

  function formulaToDisplay(expression) {
    let text = String(expression || "");
    const { variables, functions } = formulaMetadataMaps();
    const sortedFunctions = [...functions].sort(
      (left, right) => right.internal.length - left.internal.length
    );
    for (const item of sortedFunctions) {
      const pattern = new RegExp(
        `\\b${escapeFormulaPattern(item.internal)}\\b(?=\\s*\\()`,
        "g"
      );
      text = text.replace(pattern, item.display);
    }
    const sortedVariables = [...variables].sort(
      (left, right) => right.internal.length - left.internal.length
    );
    for (const item of sortedVariables) {
      const pattern = new RegExp(
        `\\b${escapeFormulaPattern(item.internal)}\\b`,
        "g"
      );
      text = text.replace(pattern, item.display);
    }
    return text;
  }

  function formulaFromDisplay(display) {
    let text = String(display || "");
    const { variables, functions } = formulaMetadataMaps();
    const pairs = [...functions, ...variables]
      .filter((item) => item.display && item.internal)
      .sort((left, right) => right.display.length - left.display.length);
    for (const item of pairs) {
      text = text.split(item.display).join(item.internal);
    }
    return text;
  }

  function insertFormulaToken(input, token) {
    const value = input.value;
    const start = input.selectionStart ?? value.length;
    const end = input.selectionEnd ?? start;
    input.value = value.slice(0, start) + token + value.slice(end);
    const position = start + token.length;
    input.setSelectionRange(position, position);
    input.focus();
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function formulaTokenButton(label, token, className = "") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `formula-token${className ? ` ${className}` : ""}`;
    button.textContent = label;
    button.title = `插入 ${token.trim() || token}`;
    return button;
  }

  function renderFormulaPriceClassPoints() {
    if (!els.formulaPriceClassPoints) {
      return;
    }
    els.formulaPriceClassPoints.replaceChildren();
    const draft = formulaState.draft;
    if (!draft) {
      return;
    }
    for (const item of formulaPriceClassDefs()) {
      const label = document.createElement("label");
      label.className = "formula-class-field";
      const name = document.createElement("span");
      name.className = "formula-class-label";
      name.textContent = item.label;
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.inputMode = "numeric";
      input.value = String(
        draft.price_class_points?.[item.key] ?? item.default ?? 0
      );
      input.setAttribute("aria-label", `${item.label}基础分`);
      input.addEventListener("input", () => {
        if (!formulaState.draft) {
          return;
        }
        if (!formulaState.draft.price_class_points) {
          formulaState.draft.price_class_points = {};
        }
        const raw = input.value.trim();
        formulaState.draft.price_class_points[item.key] =
          raw === "" ? null : Number(raw);
        updateFormulaState();
      });
      label.append(name, input);
      els.formulaPriceClassPoints.append(label);
    }
  }

  function renderFormulaTokenModules(
    container,
    input,
    variables,
    functions
  ) {
    container.replaceChildren();

    const variableGroup = document.createElement("div");
    variableGroup.className = "formula-token-group";
    variableGroup.append(document.createTextNode("字段"));
    for (const variable of variables) {
      const button = formulaTokenButton(variable.label, variable.label);
      button.addEventListener("click", () =>
        insertFormulaToken(input, variable.label)
      );
      variableGroup.append(button);
    }
    container.append(variableGroup);

    const operatorGroup = document.createElement("div");
    operatorGroup.className = "formula-token-group";
    operatorGroup.append(document.createTextNode("运算"));
    for (const operator of FORMULA_OPERATORS) {
      const button = formulaTokenButton(
        operator.label,
        operator.token,
        "is-operator"
      );
      button.addEventListener("click", () =>
        insertFormulaToken(input, operator.token)
      );
      operatorGroup.append(button);
    }
    container.append(operatorGroup);

    const functionGroup = document.createElement("div");
    functionGroup.className = "formula-token-group";
    functionGroup.append(document.createTextNode("函数"));
    for (const fn of functions) {
      const token = `${fn.label}(`;
      const button = formulaTokenButton(fn.label, token);
      button.addEventListener("click", () =>
        insertFormulaToken(input,token)
      );
      functionGroup.append(button);
    }
    for (const value of ["0", "1", "100"]) {
      const button = formulaTokenButton(value, value, "is-operator");
      button.addEventListener("click", () =>
        insertFormulaToken(input, value)
      );
      functionGroup.append(button);
    }
    container.append(functionGroup);
  }

  function renderFormulaSections() {
    els.formulaSections.replaceChildren();
    const draft = formulaState.draft;
    if (!draft) {
      return;
    }
    const fields = formulaState.metadata?.formula_fields || [];
    const fieldByKey = new Map(fields.map((field) => [field.key, field]));
    for (const key of FORMULA_FIELD_KEYS) {
      if (!fieldByKey.has(key)) {
        fieldByKey.set(key, { key, label: key, variables: null });
      }
    }
    if (!FORMULA_FIELD_KEYS.includes(formulaState.activeField)) {
      formulaState.activeField = FORMULA_FIELD_KEYS[0];
    }
    const variables = formulaState.metadata?.variables || [];
    const functions = formulaState.metadata?.functions || [];
    const roundings = formulaState.metadata?.rounding_modes || [];

    const selector = document.createElement("div");
    selector.className = "formula-selector";
    for (const group of FORMULA_GROUPS) {
      const groupEl = document.createElement("div");
      groupEl.className = "formula-selector-group";
      const groupTitle = document.createElement("span");
      groupTitle.className = "formula-selector-title";
      groupTitle.textContent = group.title;
      groupEl.append(groupTitle);
      const buttons = document.createElement("div");
      buttons.className = "formula-selector-buttons";
      for (const key of group.keys) {
        const field = fieldByKey.get(key);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "formula-selector-btn";
        if (key === formulaState.activeField) {
          button.classList.add("is-active");
        }
        button.textContent = field.label || key;
        button.setAttribute("aria-pressed", key === formulaState.activeField ? "true" : "false");
        button.addEventListener("click", () => {
          if (formulaState.activeField === key) {
            return;
          }
          formulaState.activeField = key;
          renderFormulaSections();
        });
        buttons.append(button);
      }
      groupEl.append(buttons);
      selector.append(groupEl);
    }
    els.formulaSections.append(selector);

    const field = fieldByKey.get(formulaState.activeField);
    const key = field.key;
    const roundingKey = key.replace(/_formula$/, "_rounding");
    const editor = document.createElement("div");
    editor.className = "formula-editor-panel";

    const head = document.createElement("div");
    head.className = "formula-editor-panel-head";
    const label = document.createElement("span");
    label.className = "formula-label";
    label.textContent = field.label || key;
    const rounding = document.createElement("select");
    rounding.className = "formula-rounding";
    rounding.setAttribute("aria-label", `${field.label || key}取整方式`);
    for (const option of roundings) {
      rounding.append(new Option(option.label, option.value));
    }
    rounding.value = draft[roundingKey] || "half_up";
    rounding.addEventListener("change", () => {
      formulaState.draft[roundingKey] = rounding.value;
      updateFormulaState();
    });
    head.append(label, rounding);
    editor.append(head);

    const input = document.createElement("input");
    input.type = "text";
    input.className = "formula-input";
    input.value = formulaToDisplay(draft[key] || "");
    input.setAttribute("aria-label", `${field.label || key}公式`);
    input.addEventListener("input", () => {
      formulaState.draft[key] = formulaFromDisplay(input.value);
      updateFormulaState();
    });
    editor.append(input);

    const tokens = document.createElement("div");
    tokens.className = "formula-tokens";
    const allowed = Array.isArray(field.variables)
      ? new Set(field.variables)
      : null;
    const formulaVariables = allowed
      ? variables.filter((variable) => allowed.has(variable.name))
      : variables;
    renderFormulaTokenModules(tokens, input, formulaVariables, functions);
    editor.append(tokens);
    els.formulaSections.append(editor);
  }

  function renderFormulaHistory() {
    const history = formulaState.history || [];
    els.formulaHistoryCount.textContent = String(history.length);
    els.formulaHistory.replaceChildren();
    if (!history.length) {
      const empty = document.createElement("div");
      empty.className = "settings-history-meta";
      empty.textContent = "暂无方案版本";
      els.formulaHistory.append(empty);
      return;
    }

    for (const item of history) {
      const element = document.createElement("div");
      element.className = "settings-history-item";
      if (
        formulaState.draft &&
        item.revision === formulaState.draft.revision
      ) {
        element.classList.add("active");
      }
      const date = document.createElement("div");
      date.className = "settings-history-date";
      date.append(
        document.createTextNode(`第 ${item.revision} 版`),
        document.createTextNode(` · ${item.created_at || "—"}`)
      );
      if (
        formulaState.draft &&
        item.revision === formulaState.draft.revision
      ) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "当前编辑";
        date.append(chip);
      }
      const meta = document.createElement("div");
      meta.className = "settings-history-meta";
      const classText = formulaPriceClassDefs()
        .map(
          (def) =>
            `${def.label} ${Number(item.price_class_points?.[def.key] ?? 0)}`
        )
        .join(" / ");
      meta.textContent =
        `${item.name} · 盈利率 ${formatRatePercent(item.margin_rate)} · ` +
        `消耗率 ${formatRatePercent(item.consumption_rate)}` +
        (classText ? ` · 价类基础分：${classText}` : "");
      element.append(date, meta);
      els.formulaHistory.append(element);
    }
  }

  function renderFormulaMeta() {
    const active = activeFormulaScheme();
    els.formulaCurrent.textContent = active
      ? `当前启用：${active.name} · 第 ${active.revision} 版`
      : "当前启用：—";
    if (formulaState.draft) {
      els.formulaName.value = formulaState.draft.name || "";
      els.formulaMarginRate.value = String(
        Number((Number(formulaState.draft.margin_rate) * 100).toFixed(4))
      );
      els.formulaConsumptionRate.value = String(
        Number((Number(formulaState.draft.consumption_rate) * 100).toFixed(4))
      );
      els.formulaRevision.textContent =
        active && active.id === formulaState.selectedId
          ? `第 ${formulaState.draft.revision} 版 · 启用中`
          : `第 ${formulaState.draft.revision} 版`;
    } else {
      els.formulaName.value = "";
      els.formulaMarginRate.value = "";
      els.formulaConsumptionRate.value = "";
      els.formulaRevision.textContent = "";
    }
    renderFormulaSchemeList();
    renderFormulaHistory();
    updateFormulaState();
  }

  function renderFormulaEditor() {
    renderFormulaPriceClassPoints();
    renderFormulaSections();
    renderFormulaMeta();
  }

  async function selectFormulaScheme(schemeId, options = {}) {
    if (!schemeId || formulaState.saving) {
      return;
    }
    if (!options.force && schemeId === formulaState.selectedId) {
      return;
    }
    if (!options.force && formulaIsDirty()) {
      openConfirm({
        title: "放弃未保存的公式修改？",
        text: "切换方案将丢失当前未保存的修改。",
        confirmLabel: "放弃修改",
        danger: true,
        action: () => selectFormulaScheme(schemeId, { force: true }),
      });
      return;
    }
    try {
      const data = await api(`/api/settings/point-formulas/${schemeId}`);
      formulaState.selectedId = schemeId;
      formulaState.draft = cloneFormulaScheme(data.scheme);
      formulaState.history = data.history || [];
      formulaState.metadata = data.metadata || formulaState.metadata;
      formulaState.baseline = formulaComparable(formulaState.draft);
      formulaState.error = "";
      renderFormulaEditor();
    } catch (error) {
      toast(`无法读取积分公式方案：${error.message}`, "error", 6000);
    }
  }

  async function loadPointFormulas(selectId = null) {
    formulaState.loaded = false;
    setLoading(true);
    try {
      const data = await api("/api/settings/point-formulas");
      formulaState.schemes = data.schemes || [];
      formulaState.activeId = data.active_id ?? null;
      formulaState.metadata = data.metadata || formulaState.metadata;
      formulaState.loaded = true;

      let target = selectId || formulaState.selectedId;
      if (!formulaState.schemes.some((scheme) => scheme.id === target)) {
        target =
          formulaState.activeId ||
          formulaState.schemes[0]?.id ||
          null;
      }
      if (target) {
        await selectFormulaScheme(target, { force: true });
      } else {
        formulaState.draft = null;
        renderFormulaPriceClassPoints();
        renderFormulaSections();
        renderFormulaMeta();
      }
    } catch (error) {
      toast(`无法读取积分公式方案：${error.message}`, "error", 6000);
      formulaState.schemes = [];
      formulaState.activeId = null;
      formulaState.draft = null;
      renderFormulaMeta();
    } finally {
      setLoading(false);
    }
  }

  function uniqueFormulaName(base) {
    const names = new Set(formulaState.schemes.map((scheme) => scheme.name));
    const stem = base || "新方案";
    if (!names.has(stem)) {
      return stem;
    }
    let index = 2;
    while (names.has(`${stem} ${index}`)) {
      index += 1;
    }
    return `${stem} ${index}`;
  }

  function defaultFormulaDraft(name) {
    const draft = {
      name,
      margin_rate: 0.025,
      consumption_rate: 1.05,
      price_class_points: {},
    };
    for (const item of formulaPriceClassDefs()) {
      draft.price_class_points[item.key] = Number(item.default || 0);
    }
    for (const field of formulaState.metadata?.formula_fields || []) {
      draft[field.key] = field.default;
      draft[field.rounding_key] = field.default_rounding;
    }
    return draft;
  }

  async function createFormulaScheme(force = false) {
    if (formulaState.saving) {
      return;
    }
    if (!force && formulaIsDirty()) {
      openConfirm({
        title: "新建方案将放弃当前修改？",
        text: "当前方案有未保存的修改，新建方案不会保存这些修改。",
        confirmLabel: "继续新建",
        danger: true,
        action: () => createFormulaScheme(true),
      });
      return;
    }
    formulaState.saving = true;
    updateFormulaState();
    try {
      const payload = defaultFormulaDraft(uniqueFormulaName("新方案"));
      const data = await api("/api/settings/point-formulas", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      toast(`已新建方案「${data.scheme.name}」`, "success", 3200);
      await loadPointFormulas(data.scheme.id);
    } catch (error) {
      toast(`新建方案失败：${error.message}`, "error", 6000);
    } finally {
      formulaState.saving = false;
      updateFormulaState();
    }
  }

  async function duplicateFormulaScheme() {
    if (formulaState.saving || !formulaState.draft) {
      return;
    }
    formulaState.saving = true;
    updateFormulaState();
    try {
      const payload = formulaSchemePayload(formulaState.draft);
      payload.name = uniqueFormulaName(`${formulaState.draft.name} 副本`);
      const data = await api("/api/settings/point-formulas", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      toast(`已复制为「${data.scheme.name}」`, "success", 3200);
      await loadPointFormulas(data.scheme.id);
    } catch (error) {
      toast(`复制方案失败：${error.message}`, "error", 6000);
    } finally {
      formulaState.saving = false;
      updateFormulaState();
    }
  }

  async function saveFormulaScheme() {
    if (
      formulaState.saving ||
      !formulaState.draft ||
      !formulaState.selectedId
    ) {
      return;
    }
    const error = formulaValidationError();
    if (error) {
      toast(error, "error", 4200);
      return;
    }
    formulaState.saving = true;
    updateFormulaState();
    setLoading(true);
    try {
      const payload = formulaSchemePayload(formulaState.draft);
      payload.base_revision = formulaState.draft.revision;
      const data = await api(
        `/api/settings/point-formulas/${formulaState.selectedId}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );
      formulaState.schemes = data.schemes || formulaState.schemes;
      formulaState.activeId =
        formulaState.schemes.find((scheme) => scheme.is_active)?.id ??
        formulaState.activeId;
      formulaState.draft = cloneFormulaScheme(data.scheme);
      formulaState.history = data.history || [];
      formulaState.baseline = formulaComparable(formulaState.draft);
      renderFormulaEditor();
      let message = `公式方案已保存为第 ${data.scheme.revision} 版，新生成的积分版本生效`;
      if (data.version_upgraded) {
        message = `公式方案已升级为第 ${data.scheme.revision} 版，新生成的积分版本生效`;
      } else if (data.price_class_points_changed) {
        const recalculated = data.recalculated_latest;
        message =
          `价类基础分已保存，覆盖当前第 ${data.scheme.revision} 版` +
          (recalculated
            ? `，已重算最新商品积分大版本 ${recalculated.version_key}`
            : data.recalculate_error
              ? `，但重算最新积分失败：${data.recalculate_error}`
              : "（当前没有可重算的商品积分大版本）");
      }
      toast(
        message,
        data.recalculate_error ? "error" : "success",
        data.recalculate_error ? 7200 : 5200
      );
    } catch (error) {
      toast(`保存公式方案失败：${error.message}`, "error", 6000);
      if (error.message.includes("刷新")) {
        await loadPointFormulas(formulaState.selectedId);
      }
    } finally {
      formulaState.saving = false;
      setLoading(false);
      updateFormulaState();
    }
  }

  function askActivateFormulaScheme() {
    if (
      formulaState.saving ||
      !formulaState.selectedId ||
      formulaState.selectedId === formulaState.activeId
    ) {
      return;
    }
    const draft = formulaState.draft;
    openConfirm({
      title: "启用积分公式方案",
      text:
        `启用「${draft?.name || "当前方案"}」后，之后新生成的培育、激励积分版本` +
        "将使用该方案；已有版本保持原公式不变。当前未保存的修改不会保存。",
      confirmLabel: "确认启用",
      danger: false,
      action: activateFormulaScheme,
    });
  }

  async function activateFormulaScheme() {
    if (!formulaState.selectedId || formulaState.saving) {
      return;
    }
    formulaState.saving = true;
    updateFormulaState();
    setLoading(true);
    try {
      await api(
        `/api/settings/point-formulas/${formulaState.selectedId}/activate`,
        { method: "POST" }
      );
      toast("积分公式方案已启用", "success", 3600);
      await loadPointFormulas(formulaState.selectedId);
    } catch (error) {
      toast(`启用方案失败：${error.message}`, "error", 6000);
    } finally {
      formulaState.saving = false;
      setLoading(false);
      updateFormulaState();
    }
  }

  function askDeleteFormulaScheme() {
    if (
      formulaState.saving ||
      !formulaState.selectedId ||
      formulaState.selectedId === formulaState.activeId
    ) {
      return;
    }
    const scheme = formulaState.schemes.find(
      (item) => item.id === formulaState.selectedId
    );
    openConfirm({
      title: "删除积分公式方案",
      text: `将删除方案「${scheme?.name || "当前方案"}」及其历史版本，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: deleteFormulaScheme,
    });
  }

  async function deleteFormulaScheme() {
    if (!formulaState.selectedId || formulaState.saving) {
      return;
    }
    formulaState.saving = true;
    updateFormulaState();
    setLoading(true);
    try {
      await api(
        `/api/settings/point-formulas/${formulaState.selectedId}`,
        { method: "DELETE" }
      );
      toast("积分公式方案已删除", "success", 3200);
      formulaState.selectedId = null;
      await loadPointFormulas();
    } catch (error) {
      toast(`删除方案失败：${error.message}`, "error", 6000);
    } finally {
      formulaState.saving = false;
      setLoading(false);
      updateFormulaState();
    }
  }

  // ---------- product points ----------

  let pointsSearchTimer = null;

  function pointsHasUnsavedChanges() {
    if (state.module !== "points") {
      return false;
    }
    return (
      (pointsState.dirty && !pointsState.readOnly) ||
      (incentiveState.dirty && !incentiveState.readOnly)
    );
  }

  function renderPointsTabs() {
    const isIncentive = pointsState.tab === "incentive";
    els.pointsTabNurture.classList.toggle("active", !isIncentive);
    els.pointsTabIncentive.classList.toggle("active", isIncentive);
    els.pointsTabNurture.setAttribute(
      "aria-selected",
      isIncentive ? "false" : "true"
    );
    els.pointsTabIncentive.setAttribute(
      "aria-selected",
      isIncentive ? "true" : "false"
    );
    els.nurturePointsPane.classList.toggle("hidden", isIncentive);
    els.incentivePointsPane.classList.toggle("hidden", !isIncentive);
  }

  async function switchPointsTab(tab, options = {}) {
    if (tab === pointsState.tab) {
      return;
    }
    if (
      !options.force &&
      guardPointsDirty(() => switchPointsTab(tab, { force: true }))
    ) {
      return;
    }
    pushNavHistory({
      key: `points:${tab}`,
      module: "points",
      tab,
    });
    if (pointsState.tab === "nurture") {
      pointsState.dirty = false;
    } else {
      incentiveState.dirty = false;
    }
    pointsState.tab = tab;
    renderPointsTabs();
    renderNavTrail();
    if (!pointsState.activeVersionId) {
      return;
    }
    if (tab === "incentive") {
      await loadIncentiveVersionData(pointsState.activeVersionId);
    } else {
      const week = pointsState.weekCycles.find(
        (item) => item.id === pointsState.cycleId
      );
      await loadNurtureVersionData(
        pointsState.activeVersionId,
        options.baseDate || week?.period_end || null
      );
    }
    renderNavTrail();
  }

  function guardPointsDirty(action) {
    if (!pointsHasUnsavedChanges()) {
      return false;
    }
    openConfirm({
      title: "放弃未保存的修改？",
      text: "当前本期积分有未保存的修改，继续操作将丢失这些修改。",
      confirmLabel: "放弃修改",
      danger: true,
      action,
    });
    return true;
  }

  async function loadPointsCycleOptions() {
    try {
      const weeks = await api("/api/version-center/cycles?level=week");
      pointsState.weekCycles = weeks;
      renderPointsCycleOptions(
        pointsState.detail?.version?.cycle_id || null
      );
    } catch (error) {
      els.pointsCycleSelect.replaceChildren(
        new Option("周度版本读取失败", "")
      );
      els.pointsCycleSelect.disabled = true;
      pointsState.weekCycles = [];
      pointsState.cycleId = null;
    }
  }

  function renderPointsCycleOptions(monthCycleId = null) {
    const weeks = pointsState.weekCycles.filter(
      (week) => !monthCycleId || week.parent_id === monthCycleId
    );
    els.pointsCycleSelect.replaceChildren();
    if (!weeks.length) {
      els.pointsCycleSelect.append(
        new Option(
          monthCycleId
            ? "本月暂无小版本，请到版本中心新建"
            : "请先在版本中心新建小版本",
          ""
        )
      );
      els.pointsCycleSelect.disabled = true;
      pointsState.cycleId = null;
      return;
    }
    els.pointsCycleSelect.disabled = false;
    for (const week of weeks) {
      els.pointsCycleSelect.append(
        new Option(
          `${week.label}（${week.period_start} ~ ${week.period_end}）`,
          String(week.id)
        )
      );
    }
    let preferred = pointsState.cycleId;
    if (!weeks.some((week) => week.id === preferred)) {
      preferred =
        centerState.weekId &&
        weeks.some((week) => week.id === centerState.weekId)
          ? centerState.weekId
          : weeks[0].id;
    }
    els.pointsCycleSelect.value = String(preferred);
    pointsState.cycleId = preferred;
  }

  function renderIncentiveCycleOptions(
    monthCycleId = null,
    preferredDate = null
  ) {
    const select = els.incentiveCycleSelect;
    if (!select) {
      return;
    }
    const weeks = (pointsState.weekCycles || []).filter(
      (week) => !monthCycleId || week.parent_id === monthCycleId
    );
    select.replaceChildren();
    if (!weeks.length) {
      select.append(
        new Option(
          monthCycleId
            ? "本月暂无小版本，请到版本中心新建"
            : "请先在版本中心新建小版本",
          ""
        )
      );
      select.disabled = true;
      incentiveState.cycleId = null;
      return;
    }
    select.disabled = false;
    for (const week of weeks) {
      select.append(
        new Option(
          `${week.label}（${week.period_start} ~ ${week.period_end}）`,
          String(week.id)
        )
      );
    }
    let preferred = null;
    if (preferredDate) {
      const matched = weeks.find((week) => week.period_end === preferredDate);
      if (matched) {
        preferred = matched;
      }
    }
    if (!preferred && incentiveState.cycleId) {
      preferred = weeks.find((week) => week.id === incentiveState.cycleId);
    }
    if (!preferred && centerState.weekId) {
      preferred = weeks.find((week) => week.id === centerState.weekId);
    }
    if (!preferred) {
      preferred = weeks[0];
    }
    select.value = String(preferred.id);
    incentiveState.cycleId = preferred.id;
  }

  async function switchPointsCycle(week) {
    if (!week) {
      return;
    }
    pointsState.cycleId = week.id;
    els.pointsCycleSelect.value = String(week.id);
    if (pointsState.activeVersionId && pointsState.tab === "nurture") {
      await loadNurtureVersionData(
        pointsState.activeVersionId,
        week.period_end
      );
    }
    const option = els.pointsCycleSelect.selectedOptions[0];
    if (option) {
      toast(`已切换到 ${option.textContent}`, "success", 2600);
    }
  }

  async function activatePointsModule() {
    if (state.module === "points" && state.initialized) {
      return;
    }
    pushNavHistory({
      key: "points:nurture",
      module: "points",
      tab: "nurture",
    });
    state.module = "points";
    state.initialized = true;
    state.versions = [];
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    viewSeq += 1;

    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();

    pointsState.activeVersionId = null;
    pointsState.detail = null;
    pointsState.entries = [];
    pointsState.filtered = [];
    pointsState.selection.clear();
    pointsState.readOnly = false;
    pointsState.mode = "draft";
    pointsState.currentSmallVersion = null;
    pointsState.viewingSmallVersion = false;
    pointsState.dirty = false;
    pointsState.page = 1;
    pointsState.tab = "nurture";
    pointsState.cycleId = null;
    pointsState.filters = defaultColumnFilters(pointsFilterDefs());
    pointsState.sort = { field: "manual", order: "asc" };
    pointsState.showAll = false;
    pointsState.autoTop = true;
    pointsState.incentiveEnabledBarcodes = new Set();
    pointsState.conflicts = new Map();
    pointsState.pendingPrevious = new Map();
    pointsState.highlightBarcode = "";
    incentiveState.detail = null;
    incentiveState.periods = [];
    incentiveState.period = null;
    incentiveState.entries = [];
    incentiveState.filtered = [];
    incentiveState.selection.clear();
    incentiveState.readOnly = true;
    incentiveState.dirty = false;
    incentiveState.page = 1;
    incentiveState.filters = defaultColumnFilters(incentiveFilterDefs());
    incentiveState.sort = { field: "manual", order: "asc" };
    incentiveState.showAll = false;
    incentiveState.autoTop = true;
    incentiveState.cycleId = null;
    incentiveState.nurtureEnabledBarcodes = new Set();
    incentiveState.conflicts = new Map();
    incentiveState.pendingPrevious = new Map();
    incentiveState.highlightBarcode = "";

    await loadPointsCycleOptions();
    updateModuleUI();
    renderPointsTabs();
    clearPointsView();
    await loadPointsVersions();
    renderNavTrail();
  }

  function clearPointsView() {
    els.versionTitle.textContent = "培育商品积分";
    els.versionMeta.textContent = "请选择一个商品积分大版本";
    els.pointsSummary.replaceChildren();
    els.pointsHeadRow.replaceChildren();
    els.pointsBody.replaceChildren();
    els.pointsSearch.value = "";
    els.pointsHistoryList.replaceChildren();
    els.pointsHistoryCount.textContent = "0";
    els.pointsPageInfo.textContent = "—";
    els.pointsPrevPage.disabled = true;
    els.pointsNextPage.disabled = true;
    els.pointsSave.disabled = true;
    els.pointsBatchBar.classList.add("hidden");
    els.pointsNotice.classList.add("hidden");
    els.pointsNotice.textContent = "";
    els.pointsBackToDraft.classList.add("hidden");
    els.exportBtn.disabled = true;
    setPointsEmpty(
      true,
      "暂无商品积分",
      "请先在采集价格模块上传价格数据"
    );

    els.incentiveSummary.replaceChildren();
    els.incentiveHeadRow.replaceChildren();
    els.incentiveBody.replaceChildren();
    els.incentiveSearch.value = "";
    els.incentiveHistoryList.replaceChildren();
    els.incentiveHistoryCount.textContent = "0";
    els.incentivePageInfo.textContent = "—";
    els.incentivePrevPage.disabled = true;
    els.incentiveNextPage.disabled = true;
    els.incentiveSave.disabled = true;
    els.incentiveBatchBar.classList.add("hidden");
    els.incentiveNotice.classList.add("hidden");
    els.incentiveNotice.textContent = "";
    els.incentiveBackToCurrent.classList.add("hidden");
    els.incentiveRetry.classList.add("hidden");
    setIncentiveEmpty(
      true,
      "暂无激励期",
      "激励期只会在新的培育小版本保存后生成"
    );
  }

  function setIncentiveEmpty(show, title = "", text = "") {
    els.incentiveEmpty.classList.toggle("hidden", !show);
    const panel = els.incentiveTable.closest(".points-panel");
    if (panel) {
      panel.classList.toggle("is-empty", show);
    }
    if (show) {
      els.incentiveEmptyTitle.textContent = title;
      els.incentiveEmptyText.textContent = text;
    }
  }

  function setPointsEmpty(show, title = "", text = "") {
    els.pointsEmpty.classList.toggle("hidden", !show);
    const panel = els.pointsTable.closest(".points-panel");
    if (panel) {
      panel.classList.toggle("is-empty", show);
    }
    if (show) {
      els.pointsEmptyTitle.textContent = title;
      els.pointsEmptyText.textContent = text;
    }
  }

  async function loadPointsVersions(selectId = null) {
    const moduleKey = state.module;
    let versions;
    try {
      versions = await api("/api/product-points/versions");
    } catch (error) {
      toast(`无法读取商品积分版本：${error.message}`, "error", 6000);
      return;
    }
    if (moduleKey !== state.module) {
      return;
    }

    pointsState.versions = versions;
    renderPointsVersions();

    if (!versions.length) {
      clearPointsView();
      return;
    }

    let targetId = selectId;
    if (!targetId) {
      const stillExists = versions.some(
        (version) => version.id === pointsState.activeVersionId
      );
      targetId = stillExists
        ? pointsState.activeVersionId
        : versions[0].id;
    }
    await selectPointsVersion(targetId, { force: true });
  }

  function renderPointsVersions() {
    els.versionCount.textContent = String(pointsState.versions.length);
    els.versionList.replaceChildren();

    if (!pointsState.versions.length) {
      const empty = document.createElement("div");
      empty.className = "side-empty";
      empty.textContent = "暂无商品积分版本";
      els.versionList.append(empty);
      return;
    }

    for (const version of pointsState.versions) {
      const item = document.createElement("div");
      item.className = "version-item";
      if (version.id === pointsState.activeVersionId) {
        item.classList.add("active");
      }
      item.tabIndex = 0;
      item.setAttribute("role", "button");
      item.setAttribute(
        "aria-label",
        `查看 ${version.version_key} 商品积分版本`
      );

      const top = document.createElement("div");
      top.className = "version-top";

      const time = document.createElement("span");
      time.className = "version-time";
      time.textContent = version.version_key;

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除此商品积分版本";
      deleteButton.setAttribute("aria-label", "删除此商品积分版本");
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", (event) => {
        event.stopPropagation();
        askDeletePointsVersion(version);
      });

      top.append(time, deleteButton);

      const file = document.createElement("div");
      file.className = "version-file";
      file.textContent = version.price_version_deleted
        ? "来源价格版本已删除"
        : `价格版本 ${version.price_version_key || "—"}`;
      file.title = file.textContent;

      const chips = document.createElement("div");
      chips.className = "version-chips";
      chips.append(miniChip(`品规 ${version.item_count}`));
      if (version.inversion_count > 0) {
        chips.append(miniChip(`倒挂 ${version.inversion_count}`, true));
      }
      chips.append(miniChip(`小版本 ${version.small_version_count}`));

      item.append(top, file, chips);
      item.addEventListener("click", () => {
        if (
          guardPointsDirty(() =>
            selectPointsVersion(version.id, { force: true })
          )
        ) {
          return;
        }
        selectPointsVersion(version.id);
      });
      item.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          item.click();
        }
      });

      els.versionList.append(item);
    }
  }

  async function selectPointsVersion(versionId, options = {}) {
    if (!versionId) {
      return;
    }
    if (!options.force && guardPointsDirty(() => {
      selectPointsVersion(versionId, { force: true });
    })) {
      return;
    }

    pointsState.activeVersionId = versionId;
    state.activeVersionId = versionId;
    pointsState.page = 1;
    pointsState.selection.clear();
    pointsState.conflicts.clear();
    pointsState.pendingPrevious.clear();
    pointsState.highlightBarcode = "";
    incentiveState.page = 1;
    incentiveState.selection.clear();
    incentiveState.conflicts.clear();
    incentiveState.pendingPrevious.clear();
    incentiveState.highlightBarcode = "";
    renderPointsVersions();

    if (pointsState.tab === "incentive") {
      await loadIncentiveVersionData(versionId);
      return;
    }
    await loadNurtureVersionData(versionId);
  }

  async function loadNurtureVersionData(versionId, baseDate = null) {
    if (!versionId) {
      return;
    }
    setLoading(true);
    try {
      const query = baseDate
        ? `?base_date=${encodeURIComponent(baseDate)}`
        : "";
      const detail = await api(
        `/api/product-points/versions/${versionId}${query}`
      );
      if (
        state.module !== "points" ||
        pointsState.activeVersionId !== versionId ||
        pointsState.tab !== "nurture"
      ) {
        return;
      }
      applyPointsDetail(detail);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyPointsDetail(detail) {
    pointsState.detail = detail;
    renderPointsCycleOptions(detail.version?.cycle_id || null);
    pointsState.entries = detail.entries || [];
    pointsState.mode = detail.mode;
    pointsState.currentSmallVersion = detail.current_small_version || null;
    pointsState.viewingSmallVersion = false;
    pointsState.readOnly =
      !detail.is_latest ||
      detail.mode === "history" ||
      detail.mode === "empty";
    pointsState.dirty = false;
    pointsState.selection.clear();
    pointsState.page = 1;
    pointsState.incentiveEnabledBarcodes = new Set(
      (detail.incentive_enabled_barcodes || []).map((value) =>
        String(value || "").trim()
      )
    );
    els.pointsShowAll.checked = pointsState.showAll;
    els.pointsAutoTop.checked = pointsState.autoTop;

    const versionIndex = pointsState.versions.findIndex(
      (version) => version.id === detail.version.id
    );
    if (versionIndex >= 0) {
      pointsState.versions[versionIndex] = {
        ...pointsState.versions[versionIndex],
        ...detail.version,
      };
    }
    renderPointsVersions();

    updatePointsHeader();
    renderPointsFilters();
    computePointsFiltered();
    renderPointsTable();
    renderPointsHistory();
    updatePointsSummary();
    updatePointsControls();
    renderPointsNotice();
  }

  function updatePointsHeader() {
    const detail = pointsState.detail;
    if (!detail) {
      return;
    }
    const version = detail.version;
    const priceText = version.price_version_deleted
      ? "来源价格版本已删除"
      : `价格版本 ${version.price_version_key}`;
    const readOnlyText = pointsState.readOnly ? " · 历史版本只读" : "";
    els.versionTitle.textContent =
      `培育商品积分 ${version.version_key}`;
    els.versionMeta.textContent =
      `${priceText} · ${version.source_filename || "—"} · ` +
      `生成于 ${version.created_at} · 品规 ${version.item_count} · ` +
      `倒挂 ${version.inversion_count}${readOnlyText}`;
    els.exportBtn.disabled = false;
  }

  function renderPointsNotice() {
    const detail = pointsState.detail;
    if (!detail) {
      els.pointsNotice.classList.add("hidden");
      return;
    }
    const messages = [];
    if (pointsState.readOnly) {
      messages.push(
        "当前为历史版本，只读；如需修改请点击“返回本期编辑”。"
      );
    }
    if (detail.version.price_version_deleted) {
      messages.push("来源价格版本已删除，商品积分快照仍保留。");
    }
    if (pointsState.mode === "today") {
      messages.push(
        "今天已有小版本，保存将覆盖当天版本并递增修订号。"
      );
    } else if (pointsState.mode === "saved") {
      messages.push(
        "当前周期已有小版本，保存将覆盖该周期版本并递增修订号。"
      );
    }
    if (!messages.length) {
      els.pointsNotice.classList.add("hidden");
      els.pointsNotice.textContent = "";
      return;
    }
    els.pointsNotice.textContent = messages.join(" ");
    els.pointsNotice.classList.remove("hidden");
  }

  function renderPointsFilters() {
    els.pointsSearch.value = pointsState.filters.search;
  }

  function pointsFiltersChanged() {
    pointsState.selection.clear();
    pointsState.page = 1;
    computePointsFiltered();
    renderPointsTable();
    updatePointsSummary();
    updatePointsControls();
  }

  function computePointsFiltered() {
    const filters = pointsState.filters;
    const keyword = String(filters.search || "").trim().toLowerCase();
    const defs = pointsFilterDefs();
    const entries = (pointsState.entries || []).filter((entry) => {
      const barcode = String(entry.barcode || "").trim();
      if (entry.class_override === "incentive") {
        return false;
      }
      const isConflict = Boolean(
        barcode && pointsState.conflicts.has(barcode)
      );
      if (
        barcode &&
        pointsState.incentiveEnabledBarcodes.has(barcode) &&
        entry.class_override !== "nurture" &&
        !isConflict
      ) {
        return false;
      }
      if (
        !pointsState.showAll &&
        entry.spread !== null &&
        entry.spread !== undefined &&
        Number(entry.spread) > 0 &&
        entry.class_override !== "nurture" &&
        !isConflict
      ) {
        return false;
      }
      if (keyword) {
        const text = [entry.name, entry.barcode, entry.manufacturer]
          .join(" ")
          .toLowerCase();
        if (!text.includes(keyword)) {
          return false;
        }
      }
      return entryMatchesFilters(entry, filters, defs, "points");
    });
    pointsState.filtered = sortPointEntries(
      entries,
      pointsState.sort,
      pointsState.autoTop
    );
  }

  function sortPointEntries(entries, sort, autoTop = true) {
    const field = sort?.field || "manual";
    const descending = sort?.order === "desc";
    const list = [...entries];
    if (field === "manual") {
      const priorityOf = (entry) =>
        entry.priority === null || entry.priority === undefined
          ? Number.POSITIVE_INFINITY
          : Number(entry.priority);
      const orderOf = (entry) =>
        entry.sort_order === null || entry.sort_order === undefined
          ? null
          : Number(entry.sort_order);
      const groupOf = (entry) => {
        if (entry.is_manual) {
          return 0;
        }
        if (entry.is_enabled) {
          return 1;
        }
        return 2;
      };
      list.sort((left, right) => {
        const leftPriority = priorityOf(left);
        const rightPriority = priorityOf(right);
        if (leftPriority !== rightPriority) {
          return leftPriority - rightPriority;
        }
        const leftOrder = orderOf(left);
        const rightOrder = orderOf(right);
        if (leftOrder !== null && rightOrder !== null) {
          if (leftOrder !== rightOrder) {
            return leftOrder - rightOrder;
          }
        }
        if (autoTop) {
          const leftGroup = groupOf(left);
          const rightGroup = groupOf(right);
          if (leftGroup !== rightGroup) {
            return leftGroup - rightGroup;
          }
        }
        if (leftOrder !== rightOrder) {
          return (
            (leftOrder === null ? Number.POSITIVE_INFINITY : leftOrder) -
            (rightOrder === null ? Number.POSITIVE_INFINITY : rightOrder)
          );
        }
        return Number(left.seq || 0) - Number(right.seq || 0);
      });
      return list;
    }
    const nonNull = list.filter(
      (entry) => entry[field] !== null && entry[field] !== undefined
    );
    const nulls = list.filter(
      (entry) => entry[field] === null || entry[field] === undefined
    );
    nonNull.sort((left, right) => {
      const a = left[field];
      const b = right[field];
      const result =
        typeof a === "string" && typeof b === "string"
          ? a.localeCompare(b, "zh-CN")
          : Number(a) - Number(b);
      return descending ? -result : result;
    });
    return [...nonNull, ...nulls];
  }

  function changePointsSort(field) {
    if (pointsState.sort.field === field) {
      pointsState.sort.order = pointsState.sort.order === "asc" ? "desc" : "asc";
    } else {
      pointsState.sort = { field, order: "asc" };
    }
    pointsState.page = 1;
    computePointsFiltered();
    renderPointsTable();
  }

  function changeIncentiveSort(field) {
    if (incentiveState.sort.field === field) {
      incentiveState.sort.order =
        incentiveState.sort.order === "asc" ? "desc" : "asc";
    } else {
      incentiveState.sort = { field, order: "asc" };
    }
    incentiveState.page = 1;
    computeIncentiveFiltered();
    renderIncentiveTable();
  }

  function buildPointsHeader(rowEl, columns, context) {
    const contextData = contextState(context);
    for (const column of columns) {
      const th = document.createElement("th");
      if (column.className) {
        th.className = column.className;
      }
      const filterKey = column.noFilter
        ? null
        : column.filterKey || column.key;
      const label = document.createElement("button");
      label.type = "button";
      label.className = "th-label th-label-btn";
      label.textContent = column.label;
      if (filterKey) {
        label.title = `筛选${column.label}`;
        label.setAttribute("aria-label", `筛选${column.label}`);
        const values = contextData.filters[filterKey] || [];
        if (values.length) {
          label.classList.add("is-filtered");
        }
        label.addEventListener("click", (event) => {
          event.stopPropagation();
          openFilterPopover(filterKey, label, context);
        });
        const badge = document.createElement("span");
        badge.className = `filter-count${values.length ? "" : " hidden"}`;
        badge.textContent = values.length ? String(values.length) : "";
        label.append(badge);
      }
      th.append(label);

      if (column.sort) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "sort-btn";
        const active = contextData.sort.field === column.sort;
        button.textContent = active
          ? contextData.sort.order === "asc"
            ? "▲"
            : "▼"
          : "⇅";
        button.title = "点击切换排序";
        if (active) {
          th.classList.add("is-sorted");
        }
        button.addEventListener("click", () => {
          if (context === "points") {
            changePointsSort(column.sort);
          } else {
            changeIncentiveSort(column.sort);
          }
        });
        const tools = document.createElement("span");
        tools.className = "th-tools";
        tools.append(button);
        th.append(tools);
      }
      rowEl.append(th);
    }
  }

  function moduleLabel(module) {
    return module === "incentive" ? "激励" : module === "nurture" ? "培育" : "未定";
  }

  function classificationStateOf(entry, context) {
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = String(entry.barcode || "").trim();
    const conflict = barcode ? st.conflicts.get(barcode) : null;
    const natural = entry.natural_module || "";
    if (conflict) {
      return {
        value: "conflict",
        label: "沿用冲突",
        tone: "conflict",
        conflict,
        override: "",
        natural,
      };
    }
    const override = entry.class_override || "";
    if (override) {
      return {
        value: `manual_${override}`,
        label: `人工${moduleLabel(override)}`,
        tone: "manual",
        conflict: null,
        override,
        natural,
      };
    }
    if (natural === "nurture" || natural === "incentive") {
      return {
        value: `natural_${natural}`,
        label: `自然${moduleLabel(natural)}`,
        tone: "natural",
        conflict: null,
        override: "",
        natural,
      };
    }
    return {
      value: "natural_compat",
      label: "自然兼容",
      tone: "neutral",
      conflict: null,
      override: "",
      natural: "",
    };
  }

  function applyClassificationRowState(tr, entry, context) {
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = String(entry.barcode || "").trim();
    if (barcode && st.conflicts.has(barcode)) {
      tr.classList.add("is-conflict-row");
    }
    if (entry.class_override) {
      tr.classList.add("is-reversed-row");
    }
    if (barcode && st.highlightBarcode === barcode) {
      tr.classList.add("is-highlighted-row");
    }
  }

  function appendClassificationCell(tr, entry, context) {
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = String(entry.barcode || "").trim();
    const state = classificationStateOf(entry, context);
    const td = document.createElement("td");
    td.className = "points-class-col";
    const wrap = document.createElement("div");
    wrap.className = "points-class-cell";

    const tag = document.createElement("button");
    tag.type = "button";
    tag.className = `class-state-tag is-${state.tone}`;
    tag.textContent = state.label;
    tag.disabled = st.readOnly;
    tag.title =
      state.tone === "conflict"
        ? state.conflict.message || "上期分类与本期价格关系不一致，点击手动选择分类状态"
        : `当前状态：${state.label}，点击手动选择分类状态`;
    tag.addEventListener("click", (event) => {
      event.stopPropagation();
      openClassStatusModal(context, entry);
    });

    if (state.tone === "conflict") {
      const actions = document.createElement("div");
      actions.className = "class-reverse-actions";
      const ignoreBtn = document.createElement("button");
      ignoreBtn.type = "button";
      ignoreBtn.className = "class-reverse-btn";
      ignoreBtn.textContent = "忽略";
      ignoreBtn.disabled = st.readOnly;
      ignoreBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        dismissConflict(context, barcode);
      });
      actions.append(ignoreBtn);
      wrap.append(tag, actions);
    } else {
      wrap.append(tag);
    }
    td.append(wrap);
    tr.append(td);
  }

  function scrollHighlightedRow(context) {
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = st.highlightBarcode;
    if (!barcode) {
      return;
    }
    const tbody = context === "points" ? els.pointsBody : els.incentiveBody;
    const rows = Array.from(tbody.querySelectorAll("tr"));
    const row = rows.find((item) => item.dataset.barcode === barcode);
    if (row) {
      setTimeout(() => {
        row.scrollIntoView({ block: "center", behavior: "smooth" });
      }, 60);
    }
  }

  function renderPointsTable() {
    const total = pointsState.filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / pointsState.pageSize));
    if (pointsState.page > totalPages) {
      pointsState.page = totalPages;
    }
    const start = (pointsState.page - 1) * pointsState.pageSize;
    const items = pointsState.filtered.slice(start, start + pointsState.pageSize);
    pointsState.pageItems = items;

    els.pointsHeadRow.replaceChildren();

    const headCheck = document.createElement("th");
    headCheck.className = "select-col";
    const headCheckbox = document.createElement("input");
    headCheckbox.type = "checkbox";
    headCheckbox.disabled = pointsState.readOnly;
    const allSelected =
      items.length > 0 &&
      items.every((entry) => pointsState.selection.has(entry.item_id));
    const someSelected = items.some((entry) =>
      pointsState.selection.has(entry.item_id)
    );
    headCheckbox.checked = allSelected;
    headCheckbox.indeterminate = !allSelected && someSelected;
    headCheckbox.addEventListener("change", () => {
      for (const entry of items) {
        if (headCheckbox.checked) {
          pointsState.selection.add(entry.item_id);
        } else {
          pointsState.selection.delete(entry.item_id);
        }
      }
      renderPointsTable();
      updatePointsControls();
    });
    headCheck.append(headCheckbox);
    els.pointsHeadRow.append(headCheck);

    buildPointsHeader(els.pointsHeadRow, POINTS_COLUMNS, "points");

    els.pointsBody.replaceChildren();

    if (!items.length) {
      setPointsEmpty(
        true,
        pointsState.entries.length ? "没有匹配的商品" : "该版本暂无品规",
        pointsState.entries.length
          ? "请调整搜索关键词或筛选条件后重试"
          : "请确认价格版本中是否有有效数据"
      );
      renderPointsPagination();
      return;
    }

    setPointsEmpty(false);
    pointsState.priorityRanks = buildPriorityRankMap(pointsState.entries);
    const fragment = document.createDocumentFragment();
    for (const entry of items) {
      fragment.append(renderPointsRow(entry));
    }
    els.pointsBody.append(fragment);
    renderPointsPagination();
    scrollHighlightedRow("points");
  }

  function renderPointsRow(entry) {
    const tr = document.createElement("tr");
    tr.dataset.barcode = String(entry.barcode || "");
    tr.classList.toggle("is-disabled", !entry.is_enabled);
    applyPriorityRowStyle(tr, entry, pointsState.priorityRanks || new Map());
    applyClassificationRowState(tr, entry, "points");

    const checkCell = document.createElement("td");
    checkCell.className = "select-col";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = pointsState.selection.has(entry.item_id);
    checkbox.disabled = pointsState.readOnly;
    checkbox.setAttribute(
      "aria-label",
      `选择 ${entry.name || "商品"}`
    );
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        pointsState.selection.add(entry.item_id);
      } else {
        pointsState.selection.delete(entry.item_id);
      }
      renderPointsTable();
      updatePointsControls();
    });
    checkCell.append(checkbox);
    tr.append(checkCell);

    const addTextCell = (value, className = "") => {
      const td = document.createElement("td");
      if (className) {
        td.className = className;
      }
      td.textContent = value;
      tr.append(td);
      return td;
    };

    addTextCell(String(entry.seq), "points-num");
    addTextCell(entry.name || "—", "points-name");
    addTextCell(entry.manufacturer || "—");
    const classCell = document.createElement("td");
    const classChip = document.createElement("span");
    classChip.className = "class-chip";
    classChip.textContent = entry.price_class || "—";
    classCell.append(classChip);
    tr.append(classCell);
    addTextCell(entry.price_subclass || "—");

    const priceCell = document.createElement("td");
    priceCell.className = "points-num";
    const priceText = document.createElement("span");
    priceText.textContent = formatPrice(entry.wholesale_price);
    if (entry.price_missing) {
      priceText.className = "points-price-missing";
      priceText.title = "批发价或流通价缺失，亏损/基础积分按 0 处理";
    }
    priceCell.append(priceText);
    tr.append(priceCell);

    addTextCell(formatSignedPrice(entry.spread), "points-num");
    addTextCell(formatPoints(entry.loss_points), "points-num");
    addTextCell(formatPoints(entry.base_points), "points-num");
    addTextCell(formatPoints(entry.estimated_points), "points-num");
    addTextCell(formatPoints(entry.previous_points), "points-num");

    const currentCell = document.createElement("td");
    currentCell.className = "points-num";
    if (pointsState.readOnly) {
      const span = document.createElement("span");
      span.className = "points-readonly-value";
      span.textContent = formatPoints(entry.current_points);
      currentCell.append(span);
    } else {
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.value = String(entry.current_points ?? 0);
      input.dataset.itemId = String(entry.item_id);
      input.setAttribute(
        "aria-label",
        `${entry.name || "商品"}本期积分`
      );
      input.addEventListener("input", () => {
        const raw = input.value.trim();
        if (raw === "") {
          markPointsInvalid(input, true);
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(input, true);
          return;
        }
        markPointsInvalid(input, false);
        entry.current_points = value;
        pointsState.dirty = true;
        updatePointsSummary();
        updatePointsControls();
      });
      input.addEventListener("blur", () => {
        if (input.value.trim() === "") {
          input.value = "0";
          entry.current_points = 0;
          markPointsInvalid(input, false);
          pointsState.dirty = true;
          updatePointsSummary();
          updatePointsControls();
        }
      });
      currentCell.append(input);
    }
    tr.append(currentCell);

    const priorityCell = document.createElement("td");
    priorityCell.className = "points-priority";
    if (pointsState.readOnly) {
      priorityCell.textContent =
        entry.priority === null || entry.priority === undefined
          ? "—"
          : String(entry.priority);
    } else {
      const priorityInput = document.createElement("input");
      priorityInput.type = "number";
      priorityInput.min = "0";
      priorityInput.step = "1";
      priorityInput.placeholder = "—";
      priorityInput.dataset.priorityInput = "true";
      priorityInput.value =
        entry.priority === null || entry.priority === undefined
          ? ""
          : String(entry.priority);
      priorityInput.addEventListener("input", () => {
        const raw = priorityInput.value.trim();
        if (raw === "") {
          entry.priority = null;
          markPointsInvalid(priorityInput, false);
          pointsState.dirty = true;
          updatePointsControls();
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(priorityInput, true);
          return;
        }
        markPointsInvalid(priorityInput, false);
        entry.priority = value;
        pointsState.dirty = true;
        updatePointsControls();
      });
      priorityInput.addEventListener("blur", (event) => {
        applyPriorityBlur("points", entry, priorityInput, event);
      });
      priorityCell.append(priorityInput);
    }
    tr.append(priorityCell);

    const enabledCell = document.createElement("td");
    enabledCell.className = "points-flag";
    const enabled = document.createElement("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(entry.is_enabled);
    enabled.disabled = pointsState.readOnly;
    enabled.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否启用`
    );
    enabled.addEventListener("change", () => {
      entry.is_enabled = enabled.checked;
      pointsState.dirty = true;
      pointsState.page = 1;
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });
    enabledCell.append(enabled);
    tr.append(enabledCell);

    const manualCell = document.createElement("td");
    manualCell.className = "points-flag";
    const manual = document.createElement("input");
    manual.type = "checkbox";
    manual.checked = Boolean(entry.is_manual);
    manual.disabled = pointsState.readOnly;
    manual.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否人工赋分`
    );
    manual.addEventListener("change", () => {
      entry.is_manual = manual.checked;
      entry.estimated_points = entry.is_manual
        ? entry.loss_based_points
        : entry.class_points;
      entry.current_points = entry.estimated_points;
      pointsState.dirty = true;
      pointsState.page = 1;
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });
    manualCell.append(manual);
    tr.append(manualCell);

    appendClassificationCell(tr, entry, "points");
    attachRowDrag(tr, entry, "points");
    return tr;
  }

  function buildPriorityRankMap(entries) {
    const values = Array.from(
      new Set(
        entries
          .map((entry) => entry.priority)
          .filter((value) => value !== null && value !== undefined)
          .map((value) => Number(value))
      )
    ).sort((left, right) => left - right);
    return new Map(values.map((value, index) => [value, index + 1]));
  }

  function applyPriorityRowStyle(tr, entry, ranks) {
    if (entry.priority === null || entry.priority === undefined) {
      return;
    }
    const rank = ranks.get(Number(entry.priority));
    if (!rank) {
      return;
    }
    const tone = ((rank - 1) % 6) + 1;
    tr.classList.add("has-priority", `priority-rank-${tone}`);
    tr.dataset.priorityRank = String(rank);
  }

  function applyPriorityBlur(context, entry, input, event) {
    const st = context === "points" ? pointsState : incentiveState;
    if (st.readOnly) {
      return;
    }
    const raw = input.value.trim();
    const related = event?.relatedTarget;
    const movingToPriorityInput = Boolean(
      related &&
        related.matches?.("input[data-priority-input]") &&
        related.closest("tbody") === input.closest("tbody")
    );
    if (raw === "") {
      if (entry.priority !== null && entry.priority !== undefined) {
        entry.priority = null;
        st.dirty = true;
        st.sort = { field: "manual", order: "asc" };
        st.page = 1;
        if (!movingToPriorityInput) {
          if (context === "points") {
            computePointsFiltered();
            renderPointsTable();
            updatePointsSummary();
            updatePointsControls();
          } else {
            computeIncentiveFiltered();
            renderIncentiveTable();
            updateIncentiveSummary();
            updateIncentiveControls();
          }
        }
      }
      return;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value < 0) {
      markPointsInvalid(input, true);
      return;
    }
    markPointsInvalid(input, false);
    entry.priority = value;
    entry.is_enabled = true;
    st.dirty = true;
    st.sort = { field: "manual", order: "asc" };
    st.page = 1;
    if (!movingToPriorityInput) {
      if (context === "points") {
        computePointsFiltered();
        renderPointsTable();
        updatePointsSummary();
        updatePointsControls();
      } else {
        computeIncentiveFiltered();
        renderIncentiveTable();
        updateIncentiveSummary();
        updateIncentiveControls();
      }
    }
  }

  function dragAllowed(context) {
    const st = context === "points" ? pointsState : incentiveState;
    if (st.readOnly || st.sort.field !== "manual") {
      return false;
    }
    if (String(st.filters.search || "").trim()) {
      return false;
    }
    for (const value of Object.values(st.filters)) {
      if (Array.isArray(value) && value.length) {
        return false;
      }
    }
    return true;
  }

  function attachRowDrag(tr, entry, context) {
    tr.dataset.itemId = String(entry.item_id);
    let timer = null;
    let dragging = false;
    let startY = 0;
    let targetId = null;
    let selectGuard = null;

    const beginDragGuard = () => {
      document.body.classList.add("is-row-dragging");
      const selection = window.getSelection?.();
      if (selection) {
        selection.removeAllRanges();
      }
      if (selectGuard) {
        return;
      }
      selectGuard = (event) => event.preventDefault();
      document.addEventListener("selectstart", selectGuard);
    };

    const endDragGuard = () => {
      document.body.classList.remove("is-row-dragging");
      if (selectGuard) {
        document.removeEventListener("selectstart", selectGuard);
        selectGuard = null;
      }
    };

    const clearTimer = () => {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    };

    const clearTarget = () => {
      for (const row of tr.parentElement?.children || []) {
        row.classList.remove("is-drop-target");
      }
    };

    tr.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) {
        return;
      }
      if (event.target.closest("input, button, textarea, a")) {
        return;
      }
      if (!dragAllowed(context)) {
        return;
      }
      startY = event.clientY;
      timer = setTimeout(() => {
        timer = null;
        dragging = true;
        targetId = null;
        beginDragGuard();
        tr.classList.add("is-dragging");
        try {
          tr.setPointerCapture(event.pointerId);
        } catch {
          /* 某些浏览器不支持捕获 */
        }
        toast("已进入拖动排序，移动到目标位置后松开", "success", 2200);
      }, 380);
    });

    tr.addEventListener("pointermove", (event) => {
      if (!dragging) {
        if (timer && Math.abs(event.clientY - startY) > 8) {
          clearTimer();
        }
        return;
      }
      const rows = Array.from(tr.parentElement?.children || []).filter(
        (row) => row.dataset.itemId
      );
      clearTarget();
      for (const row of rows) {
        const rect = row.getBoundingClientRect();
        if (event.clientY >= rect.top && event.clientY <= rect.bottom) {
          if (row !== tr) {
            row.classList.add("is-drop-target");
            targetId = Number(row.dataset.itemId);
          }
          break;
        }
      }
    });

    const finish = () => {
      clearTimer();
      if (!dragging) {
        return;
      }
      dragging = false;
      endDragGuard();
      tr.classList.remove("is-dragging");
      clearTarget();
      if (targetId === null || targetId === entry.item_id) {
        return;
      }
      const st = context === "points" ? pointsState : incentiveState;
      const list = sortPointEntries(st.entries, {
        field: "manual",
        order: "asc",
      });
      const from = list.findIndex((item) => item.item_id === entry.item_id);
      const to = list.findIndex((item) => item.item_id === targetId);
      if (from < 0 || to < 0) {
        return;
      }
      const [moved] = list.splice(from, 1);
      list.splice(to, 0, moved);
      list.forEach((item, index) => {
        item.sort_order = index + 1;
      });
      st.entries = list;
      st.dirty = true;
      if (context === "points") {
        computePointsFiltered();
        renderPointsTable();
        updatePointsSummary();
        updatePointsControls();
      } else {
        computeIncentiveFiltered();
        renderIncentiveTable();
        updateIncentiveSummary();
        updateIncentiveControls();
      }
      toast("顺序已调整，保存后生效", "success", 2600);
    };

    tr.addEventListener("pointerup", finish);
    tr.addEventListener("pointercancel", () => {
      clearTimer();
      dragging = false;
      endDragGuard();
      tr.classList.remove("is-dragging");
      clearTarget();
    });
    tr.addEventListener("dragstart", (event) => event.preventDefault());
    tr.addEventListener("pointerleave", () => {
      if (!dragging) {
        clearTimer();
      }
    });
  }

  function markPointsInvalid(input, invalid) {
    const cell = input.closest("td");
    if (cell) {
      cell.classList.toggle("is-invalid", invalid);
    }
  }

  function syncPointsInputs() {
    const byId = new Map(
      pointsState.entries.map((entry) => [
        String(entry.item_id),
        entry,
      ])
    );
    const inputs = els.pointsBody.querySelectorAll(
      "input[data-item-id]"
    );
    for (const input of inputs) {
      const entry = byId.get(input.dataset.itemId);
      if (!entry) {
        continue;
      }
      const raw = input.value.trim();
      if (raw === "") {
        input.value = "0";
        entry.current_points = 0;
        markPointsInvalid(input, false);
        continue;
      }
      const value = Number(raw);
      if (!Number.isInteger(value) || value < 0) {
        markPointsInvalid(input, true);
        return false;
      }
      markPointsInvalid(input, false);
      entry.current_points = value;
    }
    return true;
  }

  function renderPointsPagination() {
    const total = pointsState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / pointsState.pageSize)
    );
    els.pointsPageInfo.textContent = total
      ? `共 ${total} 条 · 第 ${pointsState.page} / ${totalPages} 页`
      : "共 0 条";
    els.pointsPrevPage.disabled =
      pointsState.page <= 1 || total === 0;
    els.pointsNextPage.disabled =
      total === 0 || pointsState.page >= totalPages;
    els.pointsPageSize.value = String(pointsState.pageSize);
    els.pointsPageJump.value = String(pointsState.page);
    els.pointsPageJump.max = String(totalPages);
  }

  function updatePointsSummary() {
    const entries = pointsState.entries || [];
    const total = Number(
      pointsState.detail?.summary?.product_total || entries.length
    );
    const inversion = entries.filter(
      (entry) =>
        entry.spread !== null &&
        entry.spread !== undefined &&
        Number(entry.spread) < 0
    ).length;
    const enabled = entries.filter((entry) => entry.is_enabled).length;
    const manual = entries.filter((entry) => entry.is_manual).length;
    const cards = [
      {
        label: "总商品数",
        value: total,
        tone: "",
        hint: "当前商品信息版本全部商品",
      },
      {
        label: "倒挂商品数",
        value: inversion,
        tone: "red",
        hint: `占比 ${formatRatio(inversion, total)}`,
      },
      {
        label: "启用商品数",
        value: enabled,
        tone: "blue",
        hint: `占比 ${formatRatio(enabled, total)}`,
      },
      {
        label: "人工赋分商品数",
        value: manual,
        tone: "green",
        hint: `占比 ${formatRatio(manual, total)}`,
      },
    ];

    els.pointsSummary.replaceChildren(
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
  }

  function updatePointsControls() {
    const readOnly = pointsState.readOnly;
    const canSave =
      !readOnly &&
      !pointsState.saving &&
      (pointsState.mode === "draft" || pointsState.dirty);
    els.pointsSave.disabled = !canSave;
    els.pointsSave.textContent =
      pointsState.mode === "today"
        ? "保存并覆盖今日版本"
        : "保存本期积分";
    els.pointsSave.classList.toggle("hidden", readOnly);
    els.pointsBatchBar.classList.toggle(
      "hidden",
      readOnly || pointsState.selection.size === 0
    );
    els.pointsSelectionInfo.textContent =
      `已选 ${pointsState.selection.size} 项`;
    const showSelectAll =
      pointsState.selection.size > 0 &&
      pointsState.selection.size < pointsState.filtered.length;
    els.pointsSelectAll.classList.toggle("hidden", !showSelectAll);
    if (showSelectAll) {
      els.pointsSelectAll.textContent =
        `选择全部 ${pointsState.filtered.length} 条筛选结果`;
    }
    els.pointsBatchEnable.disabled = readOnly;
    els.pointsBatchDisable.disabled = readOnly;
    els.pointsBatchManual.disabled = readOnly;
    els.pointsBatchClass.disabled = readOnly;
    els.pointsPrevPlan.disabled = readOnly;
    els.pointsBackToDraft.classList.toggle(
      "hidden",
      !(pointsState.detail?.is_latest && pointsState.viewingSmallVersion)
    );
    els.exportBtn.disabled =
      pointsState.tab === "incentive"
        ? !incentiveState.period
        : !pointsState.detail;
  }

  function renderPointsHistory() {
    const list = pointsState.detail?.small_versions || [];
    els.pointsHistoryCount.textContent = String(list.length);
    els.pointsHistoryList.replaceChildren();

    if (!list.length) {
      const empty = document.createElement("div");
      empty.className = "points-history-empty";
      empty.textContent = "暂无已保存的小版本，保存后显示。";
      els.pointsHistoryList.append(empty);
      return;
    }

    for (const small of list) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "points-history-item";
      const activeId = pointsState.currentSmallVersion?.id;
      if (
        activeId === small.id &&
        (pointsState.mode === "today" ||
          pointsState.mode === "saved" ||
          pointsState.mode === "history")
      ) {
        button.classList.add("active");
      }

      const date = document.createElement("span");
      date.className = "points-history-date";
      date.textContent =
        `${small.version_date} · 第 ${small.revision} 次保存`;
      const meta = document.createElement("span");
      meta.className = "points-history-meta";
      meta.textContent =
        `启用 ${small.enabled_count} 个 · ` +
        `测算 ${formatPoints(small.enabled_estimated_total)} · ` +
        `本期 ${formatPoints(small.enabled_current_total)}`;
      button.append(date, meta);
      button.addEventListener("click", () => {
        if (
          guardPointsDirty(() =>
            viewPointsSmallVersion(small.id)
          )
        ) {
          return;
        }
        viewPointsSmallVersion(small.id);
      });
      els.pointsHistoryList.append(button);
    }
  }

  async function viewPointsSmallVersion(smallVersionId) {
    if (!pointsState.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/small-versions/${smallVersionId}`
      );
      if (state.module !== "points") {
        return;
      }
      const smallDate = data.small_version.version_date;
      const targetWeek =
        pointsState.weekCycles.find(
          (week) => week.period_end === smallDate
        ) ||
        pointsState.weekCycles.find(
          (week) =>
            data.small_version.cycle_id !== null &&
            data.small_version.cycle_id !== undefined &&
            Number(week.id) === Number(data.small_version.cycle_id)
        ) ||
        pointsState.weekCycles.find(
          (week) =>
            week.period_start <= smallDate &&
            smallDate <= week.period_end
        );
      const editable = Boolean(
        (pointsState.detail?.is_latest || data.is_latest) && targetWeek
      );
      pointsState.entries = data.entries || [];
      pointsState.filtered = [];
      pointsState.selection.clear();
      pointsState.incentiveEnabledBarcodes = new Set(
        (data.incentive_enabled_barcodes || []).map((value) =>
          String(value || "").trim()
        )
      );
      pointsState.detail = {
        ...(pointsState.detail || {}),
        summary: data.summary || pointsState.detail?.summary,
      };
      pointsState.dirty = false;
      pointsState.readOnly = !editable;
      els.pointsAutoTop.checked = pointsState.autoTop;
      pointsState.mode = editable
        ? smallDate === todayValue()
          ? "today"
          : "saved"
        : "history";
      pointsState.currentSmallVersion = data.small_version;
      pointsState.viewingSmallVersion = true;
      pointsState.page = 1;
      if (editable && targetWeek) {
        pointsState.cycleId = targetWeek.id;
        els.pointsCycleSelect.value = String(targetWeek.id);
      }
      els.versionTitle.textContent =
        `培育商品积分 ${data.version.version_key}`;
      if (editable) {
        updatePointsHeader();
        els.versionMeta.textContent +=
          ` · 正在编辑小版本 ${smallDate}` +
          `（第 ${data.small_version.revision} 次保存）`;
      } else {
        els.versionMeta.textContent =
          `历史小版本 ${smallDate} · ` +
          `第 ${data.small_version.revision} 次保存 · 只读`;
      }
      els.exportBtn.disabled = false;
      renderPointsFilters();
      computePointsFiltered();
      renderPointsTable();
      renderPointsHistory();
      updatePointsSummary();
      updatePointsControls();
      renderPointsNotice();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyPointsBatch(mutator, message) {
    if (pointsState.readOnly || !pointsState.selection.size) {
      return;
    }
    for (const entry of pointsState.entries) {
      if (pointsState.selection.has(entry.item_id)) {
        mutator(entry);
      }
    }
    pointsState.dirty = true;
    pointsState.page = 1;
    computePointsFiltered();
    renderPointsTable();
    updatePointsSummary();
    updatePointsControls();
    toast(message, "success", 2600);
  }

  function askSavePoints() {
    if (pointsState.readOnly || pointsState.saving) {
      return;
    }
    if (!syncPointsInputs()) {
      toast("本期积分必须为非负整数，请检查标注单元格", "error", 5000);
      return;
    }
    const invalid = pointsState.entries.some(
      (entry) =>
        !Number.isInteger(entry.current_points) ||
        entry.current_points < 0
    );
    if (invalid) {
      toast("存在无效的本期积分，请检查后再保存", "error", 5000);
      return;
    }
    const enabled = pointsState.entries.filter(
      (entry) => entry.is_enabled
    );
    const detail = pointsState.detail;
    const targetWeek = pointsState.weekCycles.find(
      (week) => week.id === pointsState.cycleId
    );
    const targetLabel = targetWeek
      ? `${targetWeek.label}（${targetWeek.period_end}）`
      : `${todayValue()}（今天）`;
    const existsTarget = Boolean(
      targetWeek &&
        (detail.small_versions || []).some(
          (small) => small.version_date === targetWeek.period_end
        )
    );
    const text =
      `大版本：${detail.version.version_key}；` +
      `小版本：${targetLabel}` +
      (existsTarget ? "，将覆盖该周期已有版本" : "") +
      `；品规：${pointsState.entries.length} 个；` +
      `启用：${enabled.length} 个；` +
      `启用本期积分合计：${formatPoints(
        enabled.reduce(
          (sum, entry) => sum + entry.current_points,
          0
        )
      )}。保存后历史版本保持只读。`;
    openConfirm({
      title: "保存培育商品积分",
      text,
      confirmLabel: "确认保存",
      danger: false,
      action: savePoints,
    });
  }

  async function savePoints(silent = false) {
    const detail = pointsState.detail;
    if (!detail || pointsState.saving) {
      return;
    }
    if (!pointsState.cycleId) {
      toast("请先选择保存到的周度小版本", "error", 4200);
      return;
    }
    const targetWeek = pointsState.weekCycles.find(
      (week) => week.id === pointsState.cycleId
    );
    const targetDate = targetWeek?.period_end || null;
    const sameSmallVersion =
      targetDate &&
      pointsState.currentSmallVersion?.version_date === targetDate;
    const existingSmall = (detail.small_versions || []).find(
      (small) => small.version_date === targetDate
    );
    if (
      existingSmall &&
      pointsState.currentSmallVersion?.id !== existingSmall.id
    ) {
      toast(
        "该周已有小版本，请先在下方小版本列表打开后再修改，避免覆盖已有数据",
        "error",
        6000
      );
      return;
    }
    pointsState.saving = true;
    updatePointsControls();
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${pointsState.activeVersionId}/save`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            entries: pointsState.entries.map((entry) => ({
              item_id: entry.item_id,
              is_enabled: Boolean(entry.is_enabled),
              is_manual: Boolean(entry.is_manual),
              current_points: Number(entry.current_points || 0),
              priority:
                entry.priority === null || entry.priority === undefined
                  ? null
                  : Number(entry.priority),
              sort_order:
                entry.sort_order === null || entry.sort_order === undefined
                  ? null
                  : Number(entry.sort_order),
            })),
            cycle_id: pointsState.cycleId,
            base_date: sameSmallVersion
              ? pointsState.currentSmallVersion.version_date
              : null,
            base_revision: sameSmallVersion
              ? pointsState.currentSmallVersion.revision
              : null,
          }),
        }
      );
      if (state.module !== "points") {
        return;
      }
      applyPointsDetail(data);
      const small = data.current_small_version;
      if (!silent) {
        toast(
          small
            ? `已保存 ${small.version_date} 小版本（第 ${small.revision} 次保存）`
            : "商品积分已保存",
          "success",
          4200
        );
      }
      if (data.incentive_error) {
        toast(
          `培育积分已保存，但激励期生成失败：${data.incentive_error}`,
          "error",
          8000
        );
      }
    } catch (error) {
      toast(error.message, "error", 6000);
      if (error.message.includes("刷新")) {
        await selectPointsVersion(pointsState.activeVersionId, {
          force: true,
        });
      }
    } finally {
      pointsState.saving = false;
      setLoading(false);
      updatePointsControls();
    }
  }

  function askDeletePointsVersion(version) {
    openConfirm({
      title: "删除商品积分大版本",
      text:
        `将删除 ${version.version_key} 商品积分大版本，` +
        `包含 ${version.item_count} 个品规、` +
        `${version.small_version_count} 个小版本及全部手工积分。` +
        "对应的激励商品积分版本也会一并删除，删除后无法恢复。",
      confirmLabel: "确认删除",
      danger: true,
      action: () => deletePointsVersion(version),
    });
  }

  async function deletePointsVersion(version) {
    setLoading(true);
    try {
      await api(`/api/product-points/versions/${version.id}`, {
        method: "DELETE",
      });
      toast("商品积分大版本已删除", "success");
      if (pointsState.activeVersionId === version.id) {
        pointsState.activeVersionId = null;
      }
      await loadPointsVersions();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function pointsExportUrl() {
    if (!pointsState.activeVersionId) {
      return "";
    }
    let url = `/api/product-points/versions/${pointsState.activeVersionId}/export`;
    if (
      (pointsState.mode === "history" || pointsState.viewingSmallVersion) &&
      pointsState.currentSmallVersion
    ) {
      url += `?small_version_id=${pointsState.currentSmallVersion.id}`;
    }
    return url;
  }

  function previousEntryMatcher(previousEntries) {
    const byName = new Map();
    const byBarcode = new Map();
    const barcodeCounts = {};
    for (const entry of previousEntries || []) {
      const barcode = String(entry.barcode || "").trim();
      byName.set(`${barcode}|${entry.name || ""}`, entry);
      if (barcode) {
        barcodeCounts[barcode] = (barcodeCounts[barcode] || 0) + 1;
        byBarcode.set(barcode, entry);
      }
    }
    return (entry) => {
      const barcode = String(entry.barcode || "").trim();
      const matched = byName.get(`${barcode}|${entry.name || ""}`);
      if (matched) {
        return matched;
      }
      if (barcode && barcodeCounts[barcode] === 1) {
        return byBarcode.get(barcode) || null;
      }
      return null;
    };
  }

  function naturalModuleOfEntry(entry) {
    if (!entry) {
      return "";
    }
    if (entry.price_missing || entry.price_review_status === "缺失") {
      return "";
    }
    if (entry.spread === null || entry.spread === undefined) {
      return "";
    }
    const value = Number(entry.spread);
    if (value > 0) {
      return "incentive";
    }
    if (value < 0) {
      return "nurture";
    }
    return "";
  }

  function applyOnePreviousSettings(entry, previous, context) {
    entry.is_enabled = Boolean(previous.is_enabled);
    entry.is_manual = Boolean(previous.is_manual);
    entry.priority =
      previous.priority === undefined ? null : previous.priority;
    entry.sort_order =
      previous.sort_order === undefined ? null : previous.sort_order;
    entry.previous_points = Number(previous.current_points || 0);
    if (context === "points") {
      entry.estimated_points = entry.is_manual
        ? Number(entry.loss_based_points || 0)
        : Number(entry.class_points || 0);
    }
    entry.current_points = entry.is_manual
      ? Number(previous.current_points || 0)
      : Number(entry.estimated_points || 0);
  }

  function applyPreviousPlanEntries(context, previousEntries) {
    const st = context === "points" ? pointsState : incentiveState;
    const previousModule = context === "points" ? "nurture" : "incentive";
    const findCurrent = previousEntryMatcher(st.entries);
    const nurtureByBarcode = new Map(
      (pointsState.entries || [])
        .filter((entry) => entry.barcode)
        .map((entry) => [String(entry.barcode).trim(), entry])
    );
    let copied = 0;
    let conflicts = 0;
    let virtualSeq = 0;
    for (const previous of previousEntries || []) {
      const barcode = String(previous.barcode || "").trim();
      const currentEntry = findCurrent(previous);
      if (!currentEntry && (!previous.is_enabled || !barcode)) {
        continue;
      }
      let naturalSource = currentEntry;
      if (!naturalSource && barcode) {
        naturalSource = nurtureByBarcode.get(barcode) || null;
      }
      const effective =
        (naturalSource && naturalSource.class_override) ||
        (currentEntry && currentEntry.class_override) ||
        naturalModuleOfEntry(naturalSource) ||
        naturalModuleOfEntry(currentEntry);
      const isConflict = Boolean(
        previous.is_enabled &&
          effective &&
          effective !== previousModule
      );
      if (isConflict) {
        conflicts += 1;
        const message =
          `上期为${moduleLabel(previousModule)}商品，` +
          `本期按价差已转为${moduleLabel(effective)}，` +
          `沿用上期方案产生分类冲突`;
        st.conflicts.set(barcode, {
          context,
          previous,
          message,
          previousModule,
          currentModule: effective,
        });
        st.pendingPrevious.set(barcode, previous);
        if (!currentEntry && context === "incentive") {
          virtualSeq += 1;
          const item = naturalSource || {};
          st.entries.push({
            item_id: -100000 - virtualSeq,
            entry_id: null,
            seq: item.seq || previous.seq || 0,
            barcode,
            name: item.name || previous.name || "",
            manufacturer: item.manufacturer || previous.manufacturer || "",
            price_class: item.price_class || previous.price_class || "",
            price_subclass:
              item.price_subclass || previous.price_subclass || "",
            wholesale_price:
              item.wholesale_price ?? previous.wholesale_price ?? null,
            market_circulation_price:
              item.market_circulation_price ??
              previous.market_circulation_price ??
              null,
            spread: item.spread ?? previous.spread ?? null,
            spread_points: 0,
            estimated_points: 0,
            previous_points: Number(previous.current_points || 0),
            current_points: 0,
            is_enabled: false,
            is_manual: false,
            priority: previous.priority ?? null,
            sort_order: previous.sort_order ?? null,
            price_review_status:
              item.price_review_status || previous.price_review_status || "",
            class_override: "",
            natural_module:
              (item.class_override ||
                naturalModuleOfEntry(item) ||
                effective),
            effective_module: effective,
            is_reversed: false,
            is_virtual_conflict: true,
          });
        }
        continue;
      }
      if (currentEntry) {
        applyOnePreviousSettings(currentEntry, previous, context);
        copied += 1;
      }
    }
    if (copied > 0) {
      st.dirty = true;
    }
    st.sort = { field: "manual", order: "asc" };
    st.page = 1;
    if (context === "points") {
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    } else {
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    }
    if (conflicts > 0) {
      toast(
        `已沿用上期方案（${copied} 个商品），其中 ${conflicts} 个商品存在分类冲突，已高亮提示，请选择是否逆转`,
        "error",
        6000
      );
    } else {
      toast(
        copied
          ? `已沿用上期方案（${copied} 个商品），可微调后保存`
          : "上期没有可沿用的商品设置",
        copied ? "success" : "error",
        3600
      );
    }
  }

  function dismissConflict(context, barcode) {
    const st = context === "points" ? pointsState : incentiveState;
    st.conflicts.delete(barcode);
    st.pendingPrevious.delete(barcode);
    if (context === "incentive") {
      st.entries = st.entries.filter(
        (entry) =>
          !(
            entry.is_virtual_conflict &&
            String(entry.barcode || "").trim() === barcode
          )
      );
    }
    if (context === "points") {
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    } else {
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    }
    toast("已忽略该分类冲突", "success", 2600);
  }

  async function reloadPointsContext(context, baseDate = null) {
    const versionId = pointsState.activeVersionId;
    if (!versionId) {
      return;
    }
    if (context === "points") {
      await loadNurtureVersionData(versionId, baseDate);
    } else {
      await loadIncentiveVersionData(versionId);
    }
  }

  function pointsSaveParams(context) {
    if (context === "points") {
      const week = pointsState.weekCycles.find(
        (item) => item.id === pointsState.cycleId
      );
      const versionDate =
        week?.period_end ||
        pointsState.currentSmallVersion?.version_date ||
        todayValue();
      const sameSmall =
        pointsState.currentSmallVersion?.version_date === versionDate;
      return {
        cycle_id: pointsState.cycleId || null,
        version_date: versionDate,
        base_revision: sameSmall
          ? pointsState.currentSmallVersion.revision
          : null,
      };
    }
    const week = pointsState.weekCycles.find(
      (item) => item.id === incentiveState.cycleId
    );
    const versionDate =
      week?.period_end ||
      incentiveState.period?.version_date ||
      todayValue();
    return {
      cycle_id: incentiveState.cycleId || null,
      version_date: versionDate,
      base_revision: null,
    };
  }

  async function performReverseEntry(
    context,
    entry,
    targetModule,
    fromConflict
  ) {
    const versionId = pointsState.activeVersionId;
    if (!versionId) {
      return;
    }
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = String(entry.barcode || "").trim();
    if (!barcode) {
      return;
    }
    const currentModule = context === "points" ? "nurture" : "incentive";
    const pendingPrevious = st.pendingPrevious.get(barcode) || null;
    const saveParams = pointsSaveParams(context);
    setLoading(true);
    try {
      await api(`/api/product-points/versions/${versionId}/overrides`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          barcode,
          target: targetModule,
          origin: fromConflict ? "previous_plan" : "manual",
          ...saveParams,
        }),
      });
      st.conflicts.delete(barcode);
      st.pendingPrevious.delete(barcode);
      if (fromConflict && context === "incentive") {
        st.entries = st.entries.filter(
          (item) =>
            !(
              item.is_virtual_conflict &&
              String(item.barcode || "").trim() === barcode
            )
        );
      }
      const targetContext =
        targetModule === "incentive" ? "incentive" : "points";
      const targetState =
        targetContext === "points" ? pointsState : incentiveState;
      targetState.highlightBarcode = barcode;
      if (!fromConflict && targetContext !== context) {
        await switchPointsTab(targetContext, {
          force: true,
          baseDate: saveParams.version_date,
        });
        toast(
          `已逆转为${moduleLabel(targetModule)}商品，两张表已同步更新并自动保存小版本`,
          "success",
          4200
        );
      } else {
        await reloadPointsContext(context, saveParams.version_date);
        const activeState =
          context === "points" ? pointsState : incentiveState;
        const updated = activeState.entries.find(
          (item) => String(item.barcode || "").trim() === barcode
        );
        if (updated && pendingPrevious) {
          applyOnePreviousSettings(updated, pendingPrevious, context);
          activeState.dirty = true;
          if (context === "points") {
            await savePoints(true);
          } else {
            await saveIncentive(true);
          }
        }
        activeState.sort = { field: "manual", order: "asc" };
        activeState.page = 1;
        if (context === "points") {
          computePointsFiltered();
          renderPointsTable();
          updatePointsSummary();
          updatePointsControls();
        } else {
          computeIncentiveFiltered();
          renderIncentiveTable();
          updateIncentiveSummary();
          updateIncentiveControls();
        }
        toast(
          `已逆转为${moduleLabel(targetModule)}商品` +
            (pendingPrevious ? "，并沿用上期设置" : "") +
            "，两张表已同步更新并自动保存小版本",
          "success",
          4200
        );
      }
      if (currentModule !== targetModule && st.highlightBarcode === barcode) {
        st.highlightBarcode = "";
      }
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function closeClassStatusModal() {
    els.classStatusOverlay?.classList.add("hidden");
    classStatusModalState = null;
  }

  function openClassStatusModal(context, entry) {
    const st = context === "points" ? pointsState : incentiveState;
    if (st.readOnly || !els.classStatusOverlay || !els.classStatusOptions) {
      return;
    }
    const state = classificationStateOf(entry, context);
    const natural = entry.natural_module || "";
    const naturalLabel =
      natural === "nurture" || natural === "incentive"
        ? `自然${moduleLabel(natural)}`
        : "自然兼容";
    const currentChoice =
      state.tone === "conflict"
        ? ""
        : state.override === "nurture"
          ? "nurture"
          : state.override === "incentive"
            ? "incentive"
            : "natural";
    const currentModule = context === "points" ? "nurture" : "incentive";
    const spreadText =
      entry.spread === null || entry.spread === undefined || entry.price_missing
        ? "价差：缺失"
        : `价差：${Number(entry.spread) > 0 ? "+" : ""}${Number(entry.spread).toFixed(2)}`;
    if (els.classStatusSubtitle) {
      els.classStatusSubtitle.textContent = `商品「${entry.name || "该商品"}」（条码 ${entry.barcode || "—"} · ${spreadText}）· 当前状态：${state.label}`;
    }

    if (els.classStatusNotice) {
      const notices = [];
      if (state.conflict) {
        notices.push(
          state.conflict.message ||
            "上期分类与本期价格关系不一致，请手动单选确定该商品的最终分类状态。"
        );
      }
      if (st.dirty) {
        notices.push(
          "当前表格有未保存的修改，确认调整分类状态将同步更新培育/激励两张表并丢弃未保存修改。"
        );
      }
      if (notices.length) {
        els.classStatusNotice.textContent = notices.join(" ");
        els.classStatusNotice.classList.remove("hidden");
        els.classStatusNotice.classList.toggle("is-danger", Boolean(st.dirty));
      } else {
        els.classStatusNotice.textContent = "";
        els.classStatusNotice.classList.add("hidden");
        els.classStatusNotice.classList.remove("is-danger");
      }
    }

    const options = [
      {
        value: "natural",
        label:
          currentChoice === "natural"
            ? `${naturalLabel}（按价差自动）`
            : `恢复自然分类（${naturalLabel}）`,
        desc:
          natural === "nurture"
            ? "按当前价差自动归入「培育商品积分」表，清除人工指定。"
            : natural === "incentive"
              ? "按当前价差自动归入「激励商品积分」表，清除人工指定。"
              : "按当前价差自动保持「自然兼容」，培育/激励两张表均可见且启用互斥。",
      },
      {
        value: "nurture",
        label: "人工培育",
        desc: "人工指定归入「培育商品积分」表，同时从激励商品积分表中隐藏。",
      },
      {
        value: "incentive",
        label: "人工激励",
        desc: "人工指定归入「激励商品积分」表，同时从培育商品积分表中隐藏。",
      },
    ];

    const initialSelected =
      currentChoice || (state.tone === "conflict" ? currentModule : "natural");

    classStatusModalState = {
      context,
      entry,
      state,
      currentChoice,
      selected: initialSelected,
    };

    const syncSelectionUI = () => {
      const selected = classStatusModalState?.selected || "";
      for (const node of els.classStatusOptions.querySelectorAll(".class-status-option")) {
        node.classList.toggle("is-selected", node.dataset.choice === selected);
      }
      if (els.classStatusConfirm) {
        const unchanged =
          classStatusModalState &&
          classStatusModalState.state.tone !== "conflict" &&
          selected === classStatusModalState.currentChoice;
        els.classStatusConfirm.disabled = !selected || Boolean(unchanged);
      }
    };

    els.classStatusOptions.replaceChildren();
    for (const opt of options) {
      const card = document.createElement("label");
      card.className = "class-status-option";
      card.dataset.choice = opt.value;
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "classStatusChoice";
      radio.value = opt.value;
      radio.checked = opt.value === initialSelected;
      radio.addEventListener("change", () => {
        if (!radio.checked || !classStatusModalState) return;
        classStatusModalState.selected = opt.value;
        syncSelectionUI();
      });
      const body = document.createElement("div");
      body.className = "class-status-option-body";
      const head = document.createElement("div");
      head.className = "class-status-option-head";
      const title = document.createElement("strong");
      title.textContent = opt.label;
      head.append(title);
      if (opt.value === currentChoice) {
        const pill = document.createElement("span");
        pill.className = "class-status-current-pill";
        pill.textContent = "当前";
        head.append(pill);
      }
      const desc = document.createElement("small");
      desc.textContent = opt.desc;
      body.append(head, desc);
      card.append(radio, body);
      els.classStatusOptions.append(card);
    }

    syncSelectionUI();
    els.classStatusOverlay.classList.remove("hidden");
  }

  function confirmClassStatusModal() {
    const payload = classStatusModalState;
    if (!payload || !payload.selected) return;
    const { context, entry, state, currentChoice, selected } = payload;
    if (state.tone !== "conflict" && selected === currentChoice) {
      closeClassStatusModal();
      return;
    }
    const barcode = String(entry.barcode || "").trim();
    const currentModule = context === "points" ? "nurture" : "incentive";
    closeClassStatusModal();
    if (selected === "natural") {
      if (entry.class_override) {
        performClearOverride(context, entry);
      } else if (state.tone === "conflict" && barcode) {
        dismissConflict(context, barcode);
      }
      return;
    }
    const fromConflict =
      state.tone === "conflict" && selected === currentModule;
    performReverseEntry(context, entry, selected, fromConflict);
  }

  function handleReverseEntry(context, entry, targetModule, fromConflict) {
    openClassStatusModal(context, entry);
  }

  async function performClearOverride(context, entry) {
    const versionId = pointsState.activeVersionId;
    if (!versionId) {
      return;
    }
    const st = context === "points" ? pointsState : incentiveState;
    const barcode = String(entry.barcode || "").trim();
    const currentModule = context === "points" ? "nurture" : "incentive";
    const saveParams = pointsSaveParams(context);
    const query = new URLSearchParams();
    if (saveParams.cycle_id !== null && saveParams.cycle_id !== undefined) {
      query.set("cycle_id", String(saveParams.cycle_id));
    }
    if (saveParams.version_date) {
      query.set("version_date", saveParams.version_date);
    }
    if (
      saveParams.base_revision !== null &&
      saveParams.base_revision !== undefined
    ) {
      query.set("base_revision", String(saveParams.base_revision));
    }
    const suffix = query.toString() ? `?${query.toString()}` : "";
    setLoading(true);
    try {
      await api(
        `/api/product-points/versions/${versionId}/overrides/${encodeURIComponent(barcode)}${suffix}`,
        { method: "DELETE" }
      );
      const natural = entry.natural_module || "";
      const targetContext =
        natural === "incentive"
          ? "incentive"
          : natural === "nurture"
            ? "points"
            : context;
      const targetState =
        targetContext === "points" ? pointsState : incentiveState;
      targetState.highlightBarcode = barcode;
      if (targetContext !== context) {
        await switchPointsTab(targetContext, {
          force: true,
          baseDate: saveParams.version_date,
        });
      } else {
        await reloadPointsContext(context, saveParams.version_date);
      }
      toast(
        "已恢复自然分类，两张表已同步更新并自动保存小版本",
        "success",
        3600
      );
      if (currentModule !== natural && st.highlightBarcode === barcode) {
        st.highlightBarcode = "";
      }
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function handleClearOverride(context, entry) {
    openClassStatusModal(context, entry);
  }

  async function loadPreviousPlan(context) {
    const versionId = pointsState.activeVersionId;
    if (!versionId) {
      return;
    }
    const st = context === "points" ? pointsState : incentiveState;
    if (st.readOnly) {
      toast("当前版本只读，不能沿用上期方案", "error", 3600);
      return;
    }
    let beforeDate = "";
    if (context === "points") {
      const week = pointsState.weekCycles.find(
        (item) => item.id === pointsState.cycleId
      );
      beforeDate =
        pointsState.currentSmallVersion?.version_date ||
        week?.period_end ||
        todayValue();
    } else {
      const week = pointsState.weekCycles.find(
        (item) => item.id === incentiveState.cycleId
      );
      beforeDate =
        incentiveState.period?.version_date ||
        week?.period_end ||
        todayValue();
    }
    setLoading(true);
    try {
      const url =
        context === "points"
          ? `/api/product-points/versions/${versionId}/previous-plan?before_date=${encodeURIComponent(beforeDate)}`
          : `/api/product-points/versions/${versionId}/incentive/previous-plan?before_date=${encodeURIComponent(beforeDate)}`;
      const data = await api(url);
      applyPreviousPlanEntries(context, data.entries || []);
    } catch (error) {
      toast(error.message, "error", 5000);
    } finally {
      setLoading(false);
    }
  }

  function askApplyPreviousPlan(context) {
    const st = context === "points" ? pointsState : incentiveState;
    if (!pointsState.activeVersionId) {
      return;
    }
    if (st.readOnly) {
      toast("当前版本只读，不能沿用上期方案", "error", 3600);
      return;
    }
    if (st.dirty) {
      openConfirm({
        title: "沿用上期方案？",
        text: "当前有未保存的修改，沿用上期方案将覆盖本期的设置。",
        confirmLabel: "继续沿用",
        danger: true,
        action: () => loadPreviousPlan(context),
      });
      return;
    }
    loadPreviousPlan(context);
  }

  // ---------- incentive points ----------

  let incentiveSearchTimer = null;

  async function loadIncentiveVersionData(versionId) {
    if (!versionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${versionId}/incentive`
      );
      if (
        state.module !== "points" ||
        pointsState.activeVersionId !== versionId ||
        pointsState.tab !== "incentive"
      ) {
        return;
      }
      applyIncentiveDetail(data);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyIncentiveDetail(data) {
    incentiveState.detail = data;
    incentiveState.periods = data.periods || [];
    incentiveState.period = data.current_period || null;
    incentiveState.entries = data.entries || [];
    incentiveState.readOnly = !data.editable;
    incentiveState.dirty = false;
    incentiveState.selection.clear();
    incentiveState.page = 1;
    incentiveState.nurtureEnabledBarcodes = new Set(
      (data.nurture_enabled_barcodes || []).map((value) =>
        String(value || "").trim()
      )
    );
    els.incentiveShowAll.checked = incentiveState.showAll;
    els.incentiveAutoTop.checked = incentiveState.autoTop;
    renderIncentiveCycleOptions(
      data.nurture_version?.cycle_id || null,
      incentiveState.period?.version_date || null
    );

    updateIncentiveHeader();

    if (!incentiveState.period) {
      incentiveState.filtered = [];
      incentiveState.filters = defaultColumnFilters(incentiveFilterDefs());
      incentiveState.sort = { field: "manual", order: "asc" };
      els.incentiveSummary.replaceChildren();
      els.incentiveHeadRow.replaceChildren();
      els.incentiveBody.replaceChildren();
      els.incentiveSearch.value = "";
      setIncentiveEmpty(
        true,
        "暂无激励期",
        data.message ||
          "激励期只会在新的培育小版本保存后生成"
      );
      renderIncentiveHistory();
      updateIncentiveControls();
      renderIncentiveNotice();
      return;
    }

    renderIncentiveFilters();
    computeIncentiveFiltered();
    renderIncentiveTable();
    renderIncentiveHistory();
    updateIncentiveSummary();
    updateIncentiveControls();
    renderIncentiveNotice();
  }

  function updateIncentiveHeader() {
    const data = incentiveState.detail;
    if (!data) {
      return;
    }
    const nurture = data.nurture_version;
    const period = incentiveState.period;
    const periodText = period
      ? `对应培育期 ${period.version_date} · 第 ${period.revision} 次保存`
      : data.message || "暂无激励期";
    const readOnlyText = incentiveState.readOnly ? " · 历史只读" : "";
    els.versionTitle.textContent =
      `激励商品积分 ${nurture.version_key}`;
    els.versionMeta.textContent =
      `价格版本 ${nurture.price_version_key} · ` +
      `${nurture.source_filename || "—"} · ${periodText}${readOnlyText}`;
    els.exportBtn.disabled = !period;
  }

  function renderIncentiveNotice() {
    const data = incentiveState.detail;
    if (!data) {
      els.incentiveNotice.classList.add("hidden");
      return;
    }
    const messages = [];
    if (data.message) {
      messages.push(data.message);
    }
    if (incentiveState.readOnly && incentiveState.period) {
      messages.push("当前为历史激励期，只读。");
    }
    if (data.can_retry) {
      messages.push("最新培育期尚未生成激励期，可点击“重试生成本期”。");
    }
    if (!messages.length) {
      els.incentiveNotice.classList.add("hidden");
      els.incentiveNotice.textContent = "";
      return;
    }
    els.incentiveNotice.textContent = messages.join(" ");
    els.incentiveNotice.classList.remove("hidden");
  }

  function renderIncentiveFilters() {
    els.incentiveSearch.value = incentiveState.filters.search;
  }

  function incentiveFiltersChanged() {
    incentiveState.selection.clear();
    incentiveState.page = 1;
    computeIncentiveFiltered();
    renderIncentiveTable();
    updateIncentiveSummary();
    updateIncentiveControls();
  }

  function computeIncentiveFiltered() {
    const filters = incentiveState.filters;
    const keyword = String(filters.search || "").trim().toLowerCase();
    const defs = incentiveFilterDefs();
    const entries = (incentiveState.entries || []).filter((entry) => {
      const barcode = String(entry.barcode || "").trim();
      if (entry.class_override === "nurture") {
        return false;
      }
      const isConflict = Boolean(
        barcode && incentiveState.conflicts.has(barcode)
      );
      if (
        barcode &&
        incentiveState.nurtureEnabledBarcodes.has(barcode) &&
        entry.class_override !== "incentive" &&
        !isConflict
      ) {
        return false;
      }
      if (
        !incentiveState.showAll &&
        entry.spread !== null &&
        entry.spread !== undefined &&
        Number(entry.spread) < 0 &&
        entry.class_override !== "incentive" &&
        !isConflict
      ) {
        return false;
      }
      if (keyword) {
        const text = [entry.name, entry.barcode, entry.manufacturer]
          .join(" ")
          .toLowerCase();
        if (!text.includes(keyword)) {
          return false;
        }
      }
      return entryMatchesFilters(entry, filters, defs, "incentive");
    });
    incentiveState.filtered = sortPointEntries(
      entries,
      incentiveState.sort,
      incentiveState.autoTop
    );
  }

  function renderIncentiveTable() {
    const total = incentiveState.filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / incentiveState.pageSize));
    if (incentiveState.page > totalPages) {
      incentiveState.page = totalPages;
    }
    const start = (incentiveState.page - 1) * incentiveState.pageSize;
    const items = incentiveState.filtered.slice(
      start,
      start + incentiveState.pageSize
    );
    incentiveState.pageItems = items;

    els.incentiveHeadRow.replaceChildren();

    const headCheck = document.createElement("th");
    headCheck.className = "select-col";
    const headCheckbox = document.createElement("input");
    headCheckbox.type = "checkbox";
    headCheckbox.disabled = incentiveState.readOnly;
    const allSelected =
      items.length > 0 &&
      items.every((entry) => incentiveState.selection.has(entry.item_id));
    const someSelected = items.some((entry) =>
      incentiveState.selection.has(entry.item_id)
    );
    headCheckbox.checked = allSelected;
    headCheckbox.indeterminate = !allSelected && someSelected;
    headCheckbox.addEventListener("change", () => {
      for (const entry of items) {
        if (headCheckbox.checked) {
          incentiveState.selection.add(entry.item_id);
        } else {
          incentiveState.selection.delete(entry.item_id);
        }
      }
      renderIncentiveTable();
      updateIncentiveControls();
    });
    headCheck.append(headCheckbox);
    els.incentiveHeadRow.append(headCheck);

    buildPointsHeader(els.incentiveHeadRow, INCENTIVE_COLUMNS, "incentive");

    els.incentiveBody.replaceChildren();

    if (!items.length) {
      setIncentiveEmpty(
        true,
        incentiveState.entries.length ? "没有匹配的商品" : "暂无可激励商品",
        incentiveState.entries.length
          ? "请调整搜索关键词或筛选条件后重试"
          : "当前价格版本没有平价或溢价商品"
      );
      renderIncentivePagination();
      return;
    }

    setIncentiveEmpty(false);
    incentiveState.priorityRanks = buildPriorityRankMap(incentiveState.entries);
    const fragment = document.createDocumentFragment();
    for (const entry of items) {
      fragment.append(renderIncentiveRow(entry));
    }
    els.incentiveBody.append(fragment);
    renderIncentivePagination();
    scrollHighlightedRow("incentive");
  }

  function renderIncentiveRow(entry) {
    const tr = document.createElement("tr");
    tr.dataset.barcode = String(entry.barcode || "");
    tr.classList.toggle("is-disabled", !entry.is_enabled);
    applyPriorityRowStyle(
      tr,
      entry,
      incentiveState.priorityRanks || new Map()
    );
    applyClassificationRowState(tr, entry, "incentive");

    const checkCell = document.createElement("td");
    checkCell.className = "select-col";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = incentiveState.selection.has(entry.item_id);
    checkbox.disabled =
      incentiveState.readOnly || Boolean(entry.is_virtual_conflict);
    checkbox.setAttribute(
      "aria-label",
      `选择 ${entry.name || "商品"}`
    );
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        incentiveState.selection.add(entry.item_id);
      } else {
        incentiveState.selection.delete(entry.item_id);
      }
      renderIncentiveTable();
      updateIncentiveControls();
    });
    checkCell.append(checkbox);
    tr.append(checkCell);

    const addTextCell = (value, className = "") => {
      const td = document.createElement("td");
      if (className) {
        td.className = className;
      }
      td.textContent = value;
      tr.append(td);
      return td;
    };

    addTextCell(String(entry.seq), "points-num");
    addTextCell(entry.name || "—", "points-name");
    addTextCell(entry.manufacturer || "—");
    const classCell = document.createElement("td");
    const classChip = document.createElement("span");
    classChip.className = "class-chip";
    classChip.textContent = entry.price_class || "—";
    classCell.append(classChip);
    tr.append(classCell);
    addTextCell(entry.price_subclass || "—");

    const priceCell = document.createElement("td");
    priceCell.className = "points-num";
    const priceText = document.createElement("span");
    priceText.textContent = formatPrice(entry.wholesale_price);
    if (entry.price_review_status === "缺失") {
      priceText.className = "points-price-missing";
      priceText.title = "该商品在采集价格中缺失，可手动启用或人工赋分";
    } else if (entry.price_review_status === "待审核") {
      priceText.className = "points-price-missing";
      priceText.title = "该价格记录在价格模块中为待审核";
    }
    priceCell.append(priceText);
    tr.append(priceCell);

    const spreadCell = document.createElement("td");
    spreadCell.className = "points-num";
    const spreadText = document.createElement("span");
    spreadText.textContent = formatSignedPrice(entry.spread);
    const spreadValue = Number(entry.spread);
    if (entry.spread === null || entry.spread === undefined) {
      spreadText.className = "price-diff-flat";
    } else if (spreadValue > 0) {
      spreadText.className = "price-diff-up";
    } else if (spreadValue < 0) {
      spreadText.className = "price-diff-down";
    } else {
      spreadText.className = "price-diff-flat";
    }
    spreadCell.append(spreadText);
    tr.append(spreadCell);

    addTextCell(formatPoints(entry.spread_points), "points-num");
    addTextCell(formatPoints(entry.estimated_points), "points-num");
    addTextCell(formatPoints(entry.previous_points), "points-num");

    const currentCell = document.createElement("td");
    currentCell.className = "points-num";
    if (incentiveState.readOnly || !entry.is_manual) {
      const span = document.createElement("span");
      span.className = entry.is_manual
        ? "points-readonly-value"
        : "points-locked-value";
      span.textContent = formatPoints(entry.current_points);
      if (!entry.is_manual && !incentiveState.readOnly) {
        span.title = "未开启人工赋分，本期自动取测算积分";
      }
      currentCell.append(span);
    } else {
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.value = String(entry.current_points ?? 0);
      input.dataset.itemId = String(entry.item_id);
      input.setAttribute(
        "aria-label",
        `${entry.name || "商品"}本期积分`
      );
      input.addEventListener("input", () => {
        const raw = input.value.trim();
        if (raw === "") {
          markPointsInvalid(input, true);
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(input, true);
          return;
        }
        markPointsInvalid(input, false);
        entry.current_points = value;
        incentiveState.dirty = true;
        updateIncentiveSummary();
        updateIncentiveControls();
      });
      input.addEventListener("blur", () => {
        if (input.value.trim() === "") {
          input.value = "0";
          entry.current_points = 0;
          markPointsInvalid(input, false);
          incentiveState.dirty = true;
          updateIncentiveSummary();
          updateIncentiveControls();
        }
      });
      currentCell.append(input);
    }
    tr.append(currentCell);

    const priorityCell = document.createElement("td");
    priorityCell.className = "points-priority";
    if (incentiveState.readOnly) {
      priorityCell.textContent =
        entry.priority === null || entry.priority === undefined
          ? "—"
          : String(entry.priority);
    } else {
      const priorityInput = document.createElement("input");
      priorityInput.type = "number";
      priorityInput.min = "0";
      priorityInput.step = "1";
      priorityInput.placeholder = "—";
      priorityInput.dataset.priorityInput = "true";
      priorityInput.value =
        entry.priority === null || entry.priority === undefined
          ? ""
          : String(entry.priority);
      priorityInput.addEventListener("input", () => {
        const raw = priorityInput.value.trim();
        if (raw === "") {
          entry.priority = null;
          markPointsInvalid(priorityInput, false);
          incentiveState.dirty = true;
          updateIncentiveControls();
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(priorityInput, true);
          return;
        }
        markPointsInvalid(priorityInput, false);
        entry.priority = value;
        incentiveState.dirty = true;
        updateIncentiveControls();
      });
      priorityInput.addEventListener("blur", (event) => {
        applyPriorityBlur("incentive", entry, priorityInput, event);
      });
      priorityCell.append(priorityInput);
    }
    tr.append(priorityCell);

    const enabledCell = document.createElement("td");
    enabledCell.className = "points-flag";
    const enabled = document.createElement("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(entry.is_enabled);
    enabled.disabled =
      incentiveState.readOnly || Boolean(entry.is_virtual_conflict);
    enabled.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否启用`
    );
    enabled.addEventListener("change", () => {
      entry.is_enabled = enabled.checked;
      incentiveState.dirty = true;
      incentiveState.page = 1;
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });
    enabledCell.append(enabled);
    tr.append(enabledCell);

    const manualCell = document.createElement("td");
    manualCell.className = "points-flag";
    const manual = document.createElement("input");
    manual.type = "checkbox";
    manual.checked = Boolean(entry.is_manual);
    manual.disabled =
      incentiveState.readOnly || Boolean(entry.is_virtual_conflict);
    manual.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否人工赋分`
    );
    manual.addEventListener("change", () => {
      entry.is_manual = manual.checked;
      entry.current_points = entry.estimated_points;
      incentiveState.dirty = true;
      incentiveState.page = 1;
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });
    manualCell.append(manual);
    tr.append(manualCell);

    appendClassificationCell(tr, entry, "incentive");
    attachRowDrag(tr, entry, "incentive");
    return tr;
  }

  function syncIncentiveInputs() {
    const byId = new Map(
      incentiveState.entries.map((entry) => [
        String(entry.item_id),
        entry,
      ])
    );
    const inputs = els.incentiveBody.querySelectorAll(
      "input[data-item-id]"
    );
    for (const input of inputs) {
      const entry = byId.get(input.dataset.itemId);
      if (!entry) {
        continue;
      }
      const raw = input.value.trim();
      if (raw === "") {
        input.value = "0";
        entry.current_points = 0;
        markPointsInvalid(input, false);
        continue;
      }
      const value = Number(raw);
      if (!Number.isInteger(value) || value < 0) {
        markPointsInvalid(input, true);
        return false;
      }
      markPointsInvalid(input, false);
      entry.current_points = value;
    }
    return true;
  }

  function renderIncentivePagination() {
    const total = incentiveState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / incentiveState.pageSize)
    );
    els.incentivePageInfo.textContent = total
      ? `共 ${total} 条 · 第 ${incentiveState.page} / ${totalPages} 页`
      : "共 0 条";
    els.incentivePrevPage.disabled =
      incentiveState.page <= 1 || total === 0;
    els.incentiveNextPage.disabled =
      total === 0 || incentiveState.page >= totalPages;
    els.incentivePageSize.value = String(incentiveState.pageSize);
    els.incentivePageJump.value = String(incentiveState.page);
    els.incentivePageJump.max = String(totalPages);
  }

  function updateIncentiveSummary() {
    const entries = incentiveState.entries || [];
    const nurtureItemCount = Number(
      incentiveState.detail?.nurture_version?.item_count || 0
    );
    const total = Number(
      incentiveState.detail?.summary?.product_total ||
        (nurtureItemCount > 0 ? nurtureItemCount : entries.length)
    );
    const premium = entries.filter(
      (entry) =>
        entry.spread !== null &&
        entry.spread !== undefined &&
        Number(entry.spread) > 0
    ).length;
    const enabled = entries.filter((entry) => entry.is_enabled).length;
    const manual = entries.filter((entry) => entry.is_manual).length;
    const cards = [
      {
        label: "总商品数",
        value: total,
        tone: "",
        hint: "当前商品积分大版本全部商品",
      },
      {
        label: "溢价商品数",
        value: premium,
        tone: "green",
        hint: `占比 ${formatRatio(premium, total)}`,
      },
      {
        label: "启用商品数",
        value: enabled,
        tone: "blue",
        hint: `占比 ${formatRatio(enabled, total)}`,
      },
      {
        label: "人工赋分商品数",
        value: manual,
        tone: "red",
        hint: `占比 ${formatRatio(manual, total)}`,
      },
    ];

    els.incentiveSummary.replaceChildren(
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
  }

  function updateIncentiveControls() {
    const readOnly = incentiveState.readOnly;
    const canSave =
      Boolean(incentiveState.period) &&
      !readOnly &&
      !incentiveState.saving &&
      incentiveState.dirty;
    els.incentiveSave.disabled = !canSave;
    els.incentiveSave.classList.toggle("hidden", readOnly);
    els.incentiveBatchBar.classList.toggle(
      "hidden",
      readOnly || incentiveState.selection.size === 0
    );
    els.incentiveSelectionInfo.textContent =
      `已选 ${incentiveState.selection.size} 项`;
    const showIncentiveSelectAll =
      incentiveState.selection.size > 0 &&
      incentiveState.selection.size < incentiveState.filtered.length;
    els.incentiveSelectAll.classList.toggle(
      "hidden",
      !showIncentiveSelectAll
    );
    if (showIncentiveSelectAll) {
      els.incentiveSelectAll.textContent =
        `选择全部 ${incentiveState.filtered.length} 条筛选结果`;
    }
    els.incentiveBatchEnable.disabled = readOnly;
    els.incentiveBatchDisable.disabled = readOnly;
    els.incentiveBatchManual.disabled = readOnly;
    els.incentiveBatchLock.disabled = readOnly;
    els.incentivePrevPlan.disabled = readOnly;
    els.incentiveCycleSelect.disabled = readOnly || !incentiveState.period;
    els.incentiveRetry.classList.toggle(
      "hidden",
      !incentiveState.detail?.can_retry || incentiveState.saving
    );
    els.incentiveBackToCurrent.classList.toggle(
      "hidden",
      !(
        readOnly &&
        incentiveState.period &&
        incentiveState.detail?.editable &&
        incentiveState.detail?.is_latest_big
      )
    );
    els.exportBtn.disabled = !incentiveState.period;
  }

  function renderIncentiveHistory() {
    const list = incentiveState.detail?.periods || [];
    els.incentiveHistoryCount.textContent = String(list.length);
    els.incentiveHistoryList.replaceChildren();

    if (!list.length) {
      const empty = document.createElement("div");
      empty.className = "points-history-empty";
      empty.textContent = "暂无激励期，保存新的培育小版本后生成。";
      els.incentiveHistoryList.append(empty);
      return;
    }

    for (const period of list) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "points-history-item";
      if (
        incentiveState.period &&
        incentiveState.period.id === period.id
      ) {
        button.classList.add("active");
      }

      const date = document.createElement("span");
      date.className = "points-history-date";
      date.textContent =
        `${period.version_date} · 第 ${period.revision} 次保存`;
      const meta = document.createElement("span");
      meta.className = "points-history-meta";
      meta.textContent =
        `启用 ${period.enabled_count} 个 · ` +
        `测算 ${formatPoints(period.enabled_estimated_total)} · ` +
        `本期 ${formatPoints(period.enabled_current_total)}`;
      button.append(date, meta);
      button.addEventListener("click", () => {
        if (guardPointsDirty(() => viewIncentivePeriod(period.id))) {
          return;
        }
        viewIncentivePeriod(period.id);
      });
      els.incentiveHistoryList.append(button);
    }
  }

  async function viewIncentivePeriod(periodId) {
    setLoading(true);
    try {
      const data = await api(
        `/api/incentive-points/periods/${periodId}`
      );
      if (state.module !== "points" || pointsState.tab !== "incentive") {
        return;
      }
      incentiveState.detail = {
        ...(incentiveState.detail || {}),
        periods: data.periods,
        current_period: data.period,
        entries: data.entries,
        summary: data.summary,
      };
      incentiveState.periods = data.periods || [];
      incentiveState.period = data.period;
      incentiveState.entries = data.entries || [];
      incentiveState.readOnly = true;
      incentiveState.dirty = false;
      incentiveState.selection.clear();
      incentiveState.page = 1;
      incentiveState.nurtureEnabledBarcodes = new Set(
        (data.nurture_enabled_barcodes || []).map((value) =>
          String(value || "").trim()
        )
      );
      renderIncentiveCycleOptions(
        data.nurture_version?.cycle_id || null,
        data.period?.version_date || null
      );
      els.incentiveAutoTop.checked = incentiveState.autoTop;
      els.versionTitle.textContent =
        `激励商品积分 ${data.incentive_version.version_key}`;
      els.versionMeta.textContent =
        `历史激励期 ${data.period.version_date} · ` +
        `第 ${data.period.revision} 次保存 · 只读`;
      els.exportBtn.disabled = false;
      renderIncentiveFilters();
      computeIncentiveFiltered();
      renderIncentiveTable();
      renderIncentiveHistory();
      updateIncentiveSummary();
      updateIncentiveControls();
      renderIncentiveNotice();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyIncentiveBatch(mutator, message) {
    if (incentiveState.readOnly || !incentiveState.selection.size) {
      return;
    }
    for (const entry of incentiveState.entries) {
      if (incentiveState.selection.has(entry.item_id)) {
        mutator(entry);
      }
    }
    incentiveState.dirty = true;
    incentiveState.page = 1;
    computeIncentiveFiltered();
    renderIncentiveTable();
    updateIncentiveSummary();
    updateIncentiveControls();
    toast(message, "success", 2600);
  }

  function askSaveIncentive() {
    if (
      incentiveState.readOnly ||
      incentiveState.saving ||
      !incentiveState.period
    ) {
      return;
    }
    if (!syncIncentiveInputs()) {
      toast("本期积分必须为非负整数，请检查标注单元格", "error", 5000);
      return;
    }
    const invalid = incentiveState.entries.some(
      (entry) =>
        !Number.isInteger(entry.current_points) ||
        entry.current_points < 0
    );
    if (invalid) {
      toast("存在无效的本期积分，请检查后再保存", "error", 5000);
      return;
    }
    const enabled = incentiveState.entries.filter(
      (entry) => entry.is_enabled && Number(entry.item_id) > 0
    );
    const period = incentiveState.period;
    const targetWeek = pointsState.weekCycles.find(
      (week) => week.id === incentiveState.cycleId
    );
    const targetDate = targetWeek?.period_end || period.version_date;
    const text =
      `大版本：${incentiveState.detail.nurture_version.version_key}；` +
      `保存到：${targetWeek ? `${targetWeek.label}（${targetDate}）` : targetDate}；` +
      `启用：${enabled.length} 个；` +
      `启用本期积分合计：${formatPoints(
        enabled.reduce(
          (sum, entry) => sum + entry.current_points,
          0
        )
      )}。保存后将覆盖本期并递增修订号。`;
    openConfirm({
      title: "保存激励商品积分",
      text,
      confirmLabel: "确认保存",
      danger: false,
      action: saveIncentive,
    });
  }

  async function saveIncentive(silent = false) {
    const period = incentiveState.period;
    if (!period || incentiveState.saving) {
      return;
    }
    incentiveState.saving = true;
    updateIncentiveControls();
    setLoading(true);
    try {
      const data = await api(
        `/api/incentive-points/periods/${period.id}/save`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            entries: incentiveState.entries
              .filter((entry) => Number(entry.item_id) > 0)
              .map((entry) => ({
                item_id: entry.item_id,
                is_enabled: Boolean(entry.is_enabled),
                is_manual: Boolean(entry.is_manual),
                current_points: Number(entry.current_points || 0),
                priority:
                  entry.priority === null || entry.priority === undefined
                    ? null
                    : Number(entry.priority),
                sort_order:
                  entry.sort_order === null || entry.sort_order === undefined
                    ? null
                    : Number(entry.sort_order),
              })),
            base_revision: period.revision,
            cycle_id: incentiveState.cycleId || null,
          }),
        }
      );
      if (state.module !== "points") {
        return;
      }
      applyIncentiveDetail(data);
      if (!silent) {
        toast(
          `已保存 ${data.current_period.version_date} 激励期` +
            `（第 ${data.current_period.revision} 次保存）`,
          "success",
          4200
        );
      }
    } catch (error) {
      toast(error.message, "error", 6000);
      if (error.message.includes("刷新")) {
        await loadIncentiveVersionData(pointsState.activeVersionId);
      }
    } finally {
      incentiveState.saving = false;
      setLoading(false);
      updateIncentiveControls();
    }
  }

  async function retryIncentive() {
    if (!pointsState.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${pointsState.activeVersionId}/incentive/ensure`,
        { method: "POST" }
      );
      if (state.module !== "points") {
        return;
      }
      applyIncentiveDetail(data);
      toast("激励期已生成", "success", 3600);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function incentiveExportUrl() {
    if (!incentiveState.period) {
      return "";
    }
    return `/api/incentive-points/periods/${incentiveState.period.id}/export`;
  }

  // ---------- point estimate ----------

  const ESTIMATE_CLEAR_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V5h6v2M7 7l1 12h8l1-12M10 11v5M14 11v5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';

  const ESTIMATE_PRESETS = [
    { key: "custom", label: "自定义方案", desc: "默认进入方案。选择后会一键清空当前方案全部商品、全部积分段的兑换上限，你可以在矩阵中逐格手工设置；如需快速生成上限，可切换到其他预设方案。" },
    { key: "balanced", label: "库存均衡方案", desc: "以各商品库存/目标为基准，先估算可用积分总量；当目标积分总和超过可用积分时，按统一比例缩放目标。再按优先级逐商品、逐积分段分配上限，使各商品预计消耗尽量接近缩放后的目标，并保留末位商品基础保底，适合首次测算和希望整体均衡覆盖的场景。" },
    { key: "priority", label: "优先级保量方案", desc: "严格按激励商品优先级顺序分配积分：高优先级商品优先满足库存/目标，剩余积分再向后续商品传递。若前面商品目标超过保底下可用的最大积分，则按最大可行量分配，同时保留末位商品基础保底，适合政策明确优先推某些品规的场景。" },
    { key: "tier_balanced", label: "分段均衡方案", desc: "在尽可能满足各商品库存/目标达成率的基础上，让同一商品在不同积分段之间的单户上限差距尽量小、分布更均匀。系统先按目标生成初始上限，再在各积分段之间进行削减与增加的交换，在不降低目标达成率的前提下缩小段间上限差距，适合希望政策上限平滑统一的场景。" },
    { key: "high_tier", label: "高分段去化方案", desc: "目标仍受库存和可用积分约束，但在积分段分配时从最高积分段向低积分段逐段填充，把更多兑换需求分配给高积分段客户，优先消耗高分段沉淀积分，适合降低高积分客户余额的目的。" },
    { key: "low_tier", label: "低分段去化方案", desc: "考虑到中低积分段客户数量多、积分总量占比高，在目标需求分配时优先从最低积分段向上填充，让低分段客户更快、更多地消耗手中积分，同时受库存目标和末位商品基础保底约束，适合提升低分段客户积分使用率。" },
  ];

  const ESTIMATE_TERMS = {
    "末位保底": "按优先级排序后的最后一个商品，不会因为前面商品先消耗积分而在某些积分段完全无法兑换。系统通过保底保留率与每段最少保留条数限制前序商品上限，确保末位商品在每个积分段保留最低可兑潜力。",
    "保底达标": "某积分段扣完所有非末位商品后，末位商品剩余可兑潜力 ≥ 保底要求，即视为保底达标。保底要求取“初始潜力 × 保留率”和“每段最少保留条数”两者中的较大值。",
    "每段最少保留": "当某积分段初始有末位商品兑换潜力时，扣减前序商品后至少还要保留的末位商品可兑换条数，用于避免保留率设置较低时该段被完全耗尽。",
    "单规格全仓需求": "假设客户不按优先级、把当前可用积分全部用于兑换某单一商品时的理论需求，计算方式为 Σ floor(客户当前积分 ÷ 该商品分值)。它不代表实际测算结果，仅用于提示客户可能跳过前序商品、直接兑换目标商品的风险。",
    "预计占比目标%": "预计需求（条）÷ 目标消耗（条）× 100%，衡量当前方案下该品规的目标达成程度；目标为 0 时显示“—”。",
    "预计占比库存%": "预计需求（条）÷ 当前库存（条）× 100%，衡量当前方案下该品规对现有库存的消耗比例；库存为 0 时显示“—”。",
    "单户累计上限（政策）": "某积分段单个客户在该商品及之前所有商品上的政策上限积分累计值，计算方式为 Σ(前序商品分值 × 该段单户上限)。它是政策允许的理论天花板，不等于每户实际都会用满；实际人均使用积分可在积分段展开明细中查看。",
    "末位初始潜力": "尚未兑换任何商品时，某积分段所有客户可用于兑换末位商品的条数之和，计算方式为 Σ floor(期初可用积分 ÷ 末位商品分值)。",
    "末位剩余潜力": "扣完所有非末位商品后、执行末位商品前，该积分段仍可用于兑换末位商品的条数之和，计算方式为 Σ floor(扣除前序商品后的剩余积分 ÷ 末位商品分值)。",
    "末位保留率": "末位剩余潜力 ÷ 末位初始潜力 × 100%，衡量末位商品在某积分段被前序商品挤占的程度；若初始潜力为 0，则按 100% 处理。",
  };
  const ESTIMATE_TERM_KEYS = Object.keys(ESTIMATE_TERMS).sort((a, b) => b.length - a.length);
  const ESTIMATE_COLLAPSED_STORAGE_KEY = "pdm.estimateCollapsedPanels";
  const ESTIMATE_EXPORT_SHEETS = [
    { key: "summary", label: "测算说明", desc: "方案基本信息、保底参数与核心汇总指标", defaultChecked: true },
    { key: "priorities", label: "商品优先级与目标", desc: "参与测算商品的优先级、卷烟条码、工业企业、分值、库存与目标设置", defaultChecked: true },
    { key: "matrix", label: "兑换上限矩阵", desc: "各积分段单户上限矩阵、右侧总上限/消耗积分及底部预计与目标消耗", defaultChecked: true },
    { key: "products", label: "商品明细", desc: "各品规预计需求、目标、库存、预计占比及单规格全仓需求", defaultChecked: true },
    { key: "tiers", label: "积分段汇总", desc: "各积分段客户数、总积分、已用/剩余积分与使用率", defaultChecked: true },
    { key: "warnings", label: "异常与预警", desc: "库存匹配异常、超目标/超库存与末位保底预警清单", defaultChecked: true },
    { key: "customers", label: "客户明细", desc: "逐户兑换推演明细（客户数较多时生成耗时较长，按需勾选）", defaultChecked: false },
  ];
  const ESTIMATE_TAB_LABELS = {
    products: "商品明细",
    tiers: "积分段汇总",
    customers: "客户明细",
    warnings: "异常与预警",
  };
  let estimateTermTimer = null;
  let estimateTermAnchor = null;

  function loadEstimateCollapsedPanels() {
    try {
      const raw = window.localStorage.getItem(ESTIMATE_COLLAPSED_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : null;
      if (parsed && typeof parsed === "object") {
        estimateState.collapsedPanels = parsed;
      }
    } catch { /* ignore */ }
  }

  function saveEstimateCollapsedPanels() {
    try {
      window.localStorage.setItem(
        ESTIMATE_COLLAPSED_STORAGE_KEY,
        JSON.stringify(estimateState.collapsedPanels || {})
      );
    } catch { /* ignore */ }
  }

  function updateEstimateCollapsedMeta() {
    const detail = estimateState.detail;
    const summary = estimateState.result?.summary;
    const allProducts = detail?.products || [];
    const enabledCount = allProducts.filter((p) => p.enabled).length;
    const presetLabel =
      ESTIMATE_PRESETS.find((p) => p.key === estimateState.selectedPreset)?.label ||
      "自定义方案";
    const metaMap = {
      priorities: allProducts.length
        ? `共 ${allProducts.length} 个商品 · 已启用 ${enabledCount} 个`
        : "暂无商品",
      preset: `当前选择：${presetLabel}`,
      matrix: summary
        ? `预计消耗 ${formatEstimateBox(summary.total_demand_box)} 箱 · 目标 ${formatEstimateBox(summary.total_target_box)} 箱`
        : "按积分段配置单户上限",
      tabs: `当前视图：${ESTIMATE_TAB_LABELS[estimateState.activeTab] || "商品明细"}`,
    };
    for (const [key, text] of Object.entries(metaMap)) {
      const el = document.querySelector(`[data-estimate-collapsed-meta="${key}"]`);
      if (el) el.textContent = text;
    }
  }

  function applyEstimateCollapsedPanels() {
    for (const panel of els.estimatePanels || []) {
      const key = panel.dataset.estimatePanel;
      const collapsed = Boolean(estimateState.collapsedPanels?.[key]);
      panel.classList.toggle("is-collapsed", collapsed);
      const toggle = panel.querySelector(`[data-estimate-collapse="${key}"]`);
      if (toggle) {
        toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
        const textEl = toggle.querySelector(".estimate-panel-toggle-text");
        if (textEl) textEl.textContent = collapsed ? "展开" : "收起";
      }
    }
    updateEstimateCollapsedMeta();
  }

  function toggleEstimatePanel(key, forceCollapsed = null) {
    if (!key) return;
    const next =
      forceCollapsed === null
        ? !Boolean(estimateState.collapsedPanels?.[key])
        : Boolean(forceCollapsed);
    estimateState.collapsedPanels = {
      ...(estimateState.collapsedPanels || {}),
      [key]: next,
    };
    saveEstimateCollapsedPanels();
    applyEstimateCollapsedPanels();
  }

  function estimateEl(tag, className = "", text = null) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== null && text !== undefined) node.textContent = String(text);
    return node;
  }

  function getEstimateTermBubble() {
    let bubble = document.getElementById("estimateTermBubble");
    if (!bubble) {
      bubble = estimateEl("div", "estimate-term-bubble hidden");
      bubble.id = "estimateTermBubble";
      document.body.append(bubble);
    }
    return bubble;
  }

  function hideEstimateTermBubble() {
    if (estimateTermTimer) { clearTimeout(estimateTermTimer); estimateTermTimer = null; }
    estimateTermAnchor = null;
    document.getElementById("estimateTermBubble")?.classList.add("hidden");
  }

  function showEstimateTermBubble(termKey, anchor) {
    const bubble = getEstimateTermBubble();
    bubble.replaceChildren();
    bubble.append(estimateEl("strong", "", termKey));
    bubble.append(estimateEl("span", "", ESTIMATE_TERMS[termKey] || ""));
    bubble.classList.remove("hidden");
    const rect = anchor.getBoundingClientRect ? anchor.getBoundingClientRect() : { left: 0, bottom: 0, top: 0, width: 0 };
    const vw = window.innerWidth || 1280;
    const vh = window.innerHeight || 800;
    bubble.style.maxWidth = `${Math.min(300, vw - 20)}px`;
    const br = bubble.getBoundingClientRect ? bubble.getBoundingClientRect() : { width: 260, height: 100 };
    let left = rect.left + rect.width / 2 - br.width / 2;
    left = Math.max(10, Math.min(left, vw - br.width - 10));
    let top = rect.bottom + 8;
    if (top + br.height > vh - 10) top = Math.max(10, rect.top - br.height - 8);
    bubble.style.left = `${left}px`;
    bubble.style.top = `${top}px`;
    estimateTermAnchor = anchor;
  }

  function createEstimateTermSpan(termKey, displayText = termKey) {
    const span = estimateEl("span", "estimate-term");
    span.append(estimateEl("span", "", displayText));
    span.append(estimateEl("sup", "estimate-term-q", "?"));
    span.setAttribute("tabindex", "0");
    span.addEventListener("mouseenter", () => {
      if (estimateTermTimer) clearTimeout(estimateTermTimer);
      estimateTermTimer = setTimeout(() => { estimateTermTimer = null; showEstimateTermBubble(termKey, span); }, 2000);
    });
    span.addEventListener("mouseleave", hideEstimateTermBubble);
    span.addEventListener("click", () => { estimateTermAnchor === span ? hideEstimateTermBubble() : showEstimateTermBubble(termKey, span); });
    return span;
  }

  function appendEstimateTermText(container, text) {
    const source = String(text ?? "");
    const matches = [];
    let cursor = 0;
    while (cursor < source.length) {
      let keyFound = null;
      for (const key of ESTIMATE_TERM_KEYS) {
        if (source.startsWith(key, cursor)) { keyFound = key; break; }
      }
      if (keyFound) { matches.push({ start: cursor, end: cursor + keyFound.length, key: keyFound }); cursor += keyFound.length; }
      else cursor += 1;
    }
    if (!matches.length) {
      if (text !== null && text !== undefined) container.append(document.createTextNode(String(text)));
      return;
    }
    let pos = 0;
    for (const m of matches) {
      if (m.start > pos) container.append(document.createTextNode(source.slice(pos, m.start)));
      container.append(createEstimateTermSpan(m.key, m.key));
      pos = m.end;
    }
    if (pos < source.length) container.append(document.createTextNode(source.slice(pos)));
  }

  function formatEstimateBox(value) {
    if (value === null || value === undefined || value === "") return "—";
    const n = Number(value);
    return Number.isNaN(n) ? String(value) : n.toLocaleString("zh-CN", { minimumFractionDigits: 3, maximumFractionDigits: 3, useGrouping: false });
  }
  function formatEstimateSignedBox(value) {
    if (value === null || value === undefined || value === "") return "—";
    const n = Number(value);
    return Number.isNaN(n) ? String(value) : `${n > 0 ? "+" : ""}${formatEstimateBox(n)}`;
  }
  function formatEstimateSignedUnits(value) {
    const n = Number(value || 0);
    return `${n > 0 ? "+" : ""}${formatPoints(Math.round(n))}`;
  }

  function estimateHasUnsavedChanges() { return Boolean(estimateState.detail && estimateState.dirty); }
  function estimateGuardDirty(action) {
    if (!estimateHasUnsavedChanges()) return false;
    openConfirm({ title: "放弃未保存的测算修改？", text: "当前积分测算方案有未保存的修改，继续操作将丢失这些修改。", confirmLabel: "放弃修改", danger: true, action });
    return true;
  }
  function runEstimateWithDirtyGuard(action) {
    if (!estimateGuardDirty(action)) action();
  }
  function estimateReadOnly() { return Boolean(estimateState.detail && estimateState.detail.status === "confirmed"); }

  function estimateProductCompare(left, right) {
    const cmp = (a, b) => {
      const av = a === null || a === undefined ? 1e12 : Number(a);
      const bv = b === null || b === undefined ? 1e12 : Number(b);
      return av - bv;
    };
    return cmp(left.priority, right.priority) || cmp(left.sort_order, right.sort_order) || Number(left.seq || 0) - Number(right.seq || 0) || Number(left.id || 0) - Number(right.id || 0);
  }
  function estimateOrderedProducts(includeDisabled = true) {
    if (!estimateState.detail) return [];
    const list = [...(estimateState.detail.products || [])];
    return (includeDisabled ? list : list.filter((p) => p.enabled)).sort(estimateProductCompare);
  }
  function estimateProductById(id) { return (estimateState.detail?.products || []).find((p) => Number(p.id) === Number(id)); }
  function estimateProductResult(id) { return (estimateState.result?.products || []).find((p) => Number(p.id) === Number(id)); }
  function estimateTierResult(seq) { return (estimateState.result?.tiers || []).find((t) => Number(t.seq) === Number(seq)); }
  function estimateTierProductResult(tierSeq, pid) {
    const tier = estimateTierResult(tierSeq);
    return tier ? (tier.per_product || []).find((p) => Number(p.product_id) === Number(pid)) : null;
  }

  function estimateConfigPayload() {
    const detail = estimateState.detail;
    if (!detail) return null;
    const caps = [];
    for (const p of detail.products || []) {
      (p.caps || []).forEach((cap, index) => caps.push({ product_id: Number(p.id), tier_seq: index + 1, cap: Number(cap || 0) }));
    }
    return {
      products: (detail.products || []).map((p) => ({
        id: Number(p.id),
        priority: p.priority === null || p.priority === undefined ? null : Number(p.priority),
        sort_order: p.sort_order === null || p.sort_order === undefined ? null : Number(p.sort_order),
        points: Number(p.points || 0), enabled: Boolean(p.enabled),
        target_box: Number(p.target_box || 0), target_carton: Number(p.target_carton || 0),
        inventory_code: String(p.inventory_code || ""),
      })),
      caps,
      guard: { retention_ratio: Number(detail.guard?.retention_ratio ?? 0.25), min_units: Number(detail.guard?.min_units ?? 1) },
    };
  }

  function estimateSnapshot() {
    return JSON.stringify({
      products: (estimateState.detail?.products || []).map((p) => ({
        id: p.id, priority: p.priority, sort_order: p.sort_order, points: p.points, enabled: p.enabled,
        target_box: p.target_box, target_carton: p.target_carton, inventory_code: p.inventory_code, caps: [...(p.caps || [])],
      })),
      guard: { ...(estimateState.detail?.guard || {}) },
      name: estimateState.detail?.name || "",
    });
  }
  function pushEstimateUndo() {
    if (!estimateState.detail) return;
    estimateState.undoStack.push(estimateSnapshot());
    if (estimateState.undoStack.length > 30) estimateState.undoStack.shift();
    updateEstimateControls();
  }
  function markEstimateDirty() {
    if (!estimateState.detail || estimateReadOnly()) return;
    estimateState.dirty = true;
    updateEstimateControls();
  }
  function closeEstimatePresetModal() {
    els.estimatePresetOverlay?.classList.add("hidden");
    estimateState.preset = null;
  }
  function updateEstimateCalcState() {
    if (!els.estimateCalcState) return;
    if (estimateState.calculating) { els.estimateCalcState.textContent = "正在测算…"; els.estimateCalcState.classList.add("is-busy"); }
    else if (estimateState.result) { els.estimateCalcState.textContent = "已更新"; els.estimateCalcState.classList.remove("is-busy"); }
    else { els.estimateCalcState.textContent = ""; els.estimateCalcState.classList.remove("is-busy"); }
  }
  function updateEstimateControls() {
    const detail = estimateState.detail;
    const readOnly = estimateReadOnly();
    const loading = estimateState.saving || estimateState.creating;
    const setD = (el, d) => { if (el) el.disabled = d; };
    els.estimateNew?.classList.toggle("hidden", !detail);
    setD(els.estimateNew, loading || !(estimateState.context?.can_create ?? false));
    setD(els.estimateDuplicate, loading || !detail);
    setD(els.estimateSave, loading || !detail || readOnly || !estimateState.dirty);
    setD(els.estimateConfirm, loading || !detail || readOnly);
    setD(els.estimateRefreshSource, loading || !detail || readOnly);
    setD(els.estimateSyncPriority, loading || !detail || readOnly);
    setD(els.estimateDelete, loading || !detail || readOnly);
    setD(els.estimateExport, loading || !detail);
    setD(els.estimateUndo, readOnly || estimateState.undoStack.length === 0);
    setD(els.estimateClearCaps, loading || !detail || readOnly);
    setD(els.estimateClearColumns, loading || !detail || readOnly);
    setD(els.estimatePresetPreview, loading || !detail || readOnly || estimateState.presetLoading || estimateState.selectedPreset === "custom");
    setD(els.estimateNameInput, loading || !detail || readOnly);
    els.estimateDirtyBadge?.classList.toggle("hidden", !estimateState.dirty || !detail);
    if (els.estimateStatusBadge) {
      els.estimateStatusBadge.textContent = detail ? `${detail.status === "confirmed" ? "已定稿" : "草稿"} · V${detail.revision}` : "未选择方案";
    }
    updateEstimateCalcState();
    updateEstimateCollapsedMeta();
  }

  function renderEstimateHeader() {
    const detail = estimateState.detail;
    if (els.estimateCycleSelect) {
      els.estimateCycleSelect.replaceChildren();
      if (!estimateState.cycles.length) {
        els.estimateCycleSelect.append(new Option("暂无周度周期", "")); els.estimateCycleSelect.disabled = true;
      } else {
        for (const c of estimateState.cycles) els.estimateCycleSelect.append(new Option(`${c.label}（${c.period_start} ~ ${c.period_end}）`, String(c.id)));
        els.estimateCycleSelect.disabled = false;
        if (estimateState.cycleId) els.estimateCycleSelect.value = String(estimateState.cycleId);
      }
    }
    if (els.estimateScenarioSelect) {
      els.estimateScenarioSelect.replaceChildren();
      if (!estimateState.scenarios.length) {
        els.estimateScenarioSelect.append(new Option("暂无方案", "")); els.estimateScenarioSelect.disabled = true;
      } else {
        for (const item of estimateState.scenarios) els.estimateScenarioSelect.append(new Option(`${item.name}（${item.status === "confirmed" ? "已定稿" : "草稿"} · V${item.revision}）`, String(item.id)));
        els.estimateScenarioSelect.disabled = false;
        if (detail) els.estimateScenarioSelect.value = String(detail.id);
      }
    }
    if (els.estimateNameInput) els.estimateNameInput.value = detail?.name || "";
    renderEstimateSourceChips();
    renderEstimatePresetPanel();
    updateEstimateControls();
  }

  function renderEstimateSourceChips() {
    if (!els.estimateSourceChips) return;
    const detail = estimateState.detail;
    const context = estimateState.context;
    els.estimateSourceChips.replaceChildren();
    const items = [
      { label: "客户积分", value: detail?.customer_version_key || context?.customer_version?.version_key || "未关联", ready: detail ? Boolean(detail.customer_version_id) : Boolean(context?.readiness?.customer?.ready), title: context?.readiness?.customer?.message },
      { label: "商品库存", value: detail?.inventory_version_key || context?.inventory_version?.version_key || "未关联", ready: detail ? Boolean(detail.inventory_version_id) : Boolean(context?.readiness?.inventory?.ready), title: context?.readiness?.inventory?.message },
      { label: "激励期", value: detail ? `${detail.incentive_version_key || ""}/${detail.incentive_period_date || ""}` : context?.incentive_period ? `${context.incentive_period.version_key}/${context.incentive_period.version_date}` : "未生成", ready: detail ? Boolean(detail.incentive_period_id) : Boolean(context?.readiness?.incentive?.ready), title: context?.readiness?.incentive?.message },
      { label: "积分区间", value: detail?.point_range_plan_date || context?.point_range?.plan_date || "未配置", ready: detail ? Boolean(detail.boundaries?.length) : Boolean(context?.readiness?.point_range?.ready), title: context?.readiness?.point_range?.message },
    ];
    for (const item of items) {
      const chip = estimateEl("span", `estimate-chip ${item.ready ? "is-ready" : "is-danger"}`, `${item.label}：${item.value}`);
      if (item.title) chip.title = item.title;
      els.estimateSourceChips.append(chip);
    }
    if (context?.enabled_product_count !== undefined) {
      const chip = estimateEl("span", `estimate-chip ${context.enabled_product_count ? "is-ready" : "is-warn"}`, `启用商品：${context.enabled_product_count} 个`);
      chip.title = context.readiness?.incentive?.message || "";
      els.estimateSourceChips.append(chip);
    }
  }

  function openEstimateReadinessTarget(key) {
    const cycle = estimateState.context?.cycle || null;
    guardNavigation(async () => {
      if (key === "customer") {
        await activateModule("customer");
        return;
      }
      if (key === "inventory") {
        await activateModule("inventory");
        return;
      }
      if (key === "incentive") {
        if (cycle?.id) {
          centerState.weekId = cycle.id;
        }
        await activateModule("points");
        await switchPointsTab("incentive", { force: true });
        return;
      }
      if (key === "point_range") {
        await enterSettings("point-range");
      }
    });
  }

  function renderEstimateEmptyState() {
    const detail = estimateState.detail;
    const context = estimateState.context;
    els.estimateEmpty.classList.toggle("hidden", Boolean(detail));
    els.estimateBody.classList.toggle("hidden", !detail);
    els.estimateSummary.classList.toggle("hidden", !detail || !estimateState.result);
    if (detail) {
      els.estimateEmpty.replaceChildren();
      return;
    }
    els.estimateEmpty.replaceChildren();
    els.estimateEmpty.classList.remove("is-standalone");
    const readinessLabels = {
      customer: "客户积分",
      inventory: "商品库存",
      incentive: "激励商品",
      point_range: "积分区间",
    };
    if (
      context?.cycle &&
      !context.can_create &&
      context.readiness &&
      Object.keys(readinessLabels).some((key) => context.readiness[key])
    ) {
      const list = estimateEl(
        "div",
        "estimate-check-list estimate-check-list-standalone"
      );
      for (const key of ["customer", "inventory", "incentive", "point_range"]) {
        const item = context.readiness[key];
        if (!item) {
          continue;
        }
        const label = readinessLabels[key] || key;
        const row = estimateEl(
          "button",
          `estimate-check-item is-link ${
            item.ready ? "is-ready" : "is-missing"
          }`
        );
        row.type = "button";
        row.title = `点击前往「${label}」`;
        row.addEventListener("click", () => openEstimateReadinessTarget(key));
        const body = estimateEl("div", "estimate-check-body");
        body.append(
          estimateEl("strong", "estimate-check-title", label),
          estimateEl("span", "estimate-check-desc", item.message || "")
        );
        row.append(
          estimateEl("span", "estimate-check-mark", item.ready ? "✓" : "!"),
          body,
          estimateEl(
            "span",
            `estimate-check-state ${item.ready ? "is-ready" : "is-missing"}`,
            item.ready ? "已就绪" : "待完善"
          ),
          estimateEl("span", "estimate-check-go", "›")
        );
        list.append(row);
      }
      if (list.childElementCount) {
        els.estimateEmpty.classList.add("is-standalone");
        els.estimateEmpty.append(list);
        return;
      }
    }
    let title = "请创建积分测算方案";
    let text = "方案会固化当前客户积分、库存、激励期、积分区间与上限矩阵，便于对比与复核。";
    if (!context?.cycle) {
      title = "尚未创建周度小版本";
      text = "请先在版本中心创建周度小版本，并准备客户积分、库存与激励商品积分数据。";
    }
    const card = estimateEl("div", "estimate-empty-card");
    const head = estimateEl("div", "estimate-empty-head");
    head.append(
      estimateEl("div", "estimate-empty-icon", "测"),
      estimateEl("span", "estimate-empty-badge", "积分测算")
    );
    card.append(head);
    card.append(estimateEl("h3", "estimate-empty-title", title));
    card.append(estimateEl("p", "estimate-empty-text", text));
    if (context && !context.can_create && context.readiness) {
      const list = estimateEl("div", "estimate-check-list");
      for (const key of ["customer", "inventory", "incentive", "point_range"]) {
        const item = context.readiness[key];
        if (!item) {
          continue;
        }
        const row = estimateEl(
          "div",
          `estimate-check-item ${item.ready ? "is-ready" : "is-missing"}`
        );
        const body = estimateEl("div", "estimate-check-body");
        body.append(
          estimateEl("strong", "estimate-check-title", readinessLabels[key] || key),
          estimateEl("span", "estimate-check-desc", item.message || "")
        );
        row.append(
          estimateEl("span", "estimate-check-mark", item.ready ? "✓" : "!"),
          body,
          estimateEl(
            "span",
            `estimate-check-state ${item.ready ? "is-ready" : "is-missing"}`,
            item.ready ? "已就绪" : "待完善"
          )
        );
        list.append(row);
      }
      if (list.childElementCount) {
        card.append(list);
      }
    }
    const footer = estimateEl("div", "estimate-empty-footer");
    if (context?.cycle && context.can_create) {
      const btn = estimateEl("button", "btn btn-primary", "新建第一个测算方案");
      btn.type = "button";
      btn.addEventListener("click", createEstimateScenario);
      footer.append(
        btn,
        estimateEl("span", "estimate-empty-footer-hint", "数据源已就绪，可直接创建方案")
      );
    } else if (context && !context.cycle) {
      const btn = estimateEl(
        "button",
        "btn btn-primary",
        "前往版本中心创建周期"
      );
      btn.type = "button";
      btn.addEventListener("click", openVersionCenterForEstimate);
      footer.append(btn);
    }
    card.append(footer);
    els.estimateEmpty.append(card);
  }

  function openVersionCenterForEstimate() {
    const cycle = estimateState.context?.cycle || null;
    const monthId = cycle?.parent_id || estimateState.context?.parent?.id || null;
    const weekId = cycle?.id || null;
    guardNavigation(() => {
      centerState.monthId = monthId;
      centerState.weekId = weekId;
      activateModule("center");
    });
  }

  function renderEstimateSummary() {
    els.estimateSummary.replaceChildren();
    const s = estimateState.result?.summary;
    if (!s) return;
    const cards = [
      { label: "客户 / 可用积分", value: formatPoints(s.customer_count), hint: `${formatPoints(s.total_points)} 分可用`, tone: "blue" },
      { label: "预计使用积分", value: formatPoints(s.total_used_points), hint: `使用率 ${formatShare(s.usage_rate)}`, tone: "green" },
      { label: "剩余积分", value: formatPoints(s.remaining_points), hint: `剩余占比 ${formatShare(s.remaining_ratio)}`, tone: s.remaining_ratio > 20 ? "red" : "gray" },
      { label: "预计兑换", value: `${formatEstimateBox(s.total_demand_box)} 箱`, hint: `${formatPoints(s.total_demand_units)} 条`, tone: "blue" },
      { label: "目标 / 库存", value: `${formatEstimateBox(s.total_target_box)} 箱`, hint: `库存 ${formatEstimateBox(s.total_stock_box)} 箱`, tone: "gray" },
      { label: "供需差（对目标）", value: `${formatEstimateSignedBox(s.gap_to_target_box)} 箱`, hint: s.target_achievement === null || s.target_achievement === undefined ? "未设置目标" : `达成率 ${formatShare(s.target_achievement)}`, tone: s.gap_to_target_box > 0.0001 ? "red" : "green" },
    ];
    for (const card of cards) {
      const node = estimateEl("div", `summary-card tone-${card.tone}`);
      node.append(estimateEl("span", "summary-label", card.label));
      node.append(estimateEl("strong", "summary-value", card.value));
      node.append(estimateEl("span", "summary-hint", card.hint));
      els.estimateSummary.append(node);
    }
  }

  function renderEstimateProducts() {
    els.estimateProducts.replaceChildren();
    if (!estimateState.detail) return;
    const readOnly = estimateReadOnly();
    const products = estimateOrderedProducts(true);
    if (!products.length) { els.estimateProducts.append(estimateEl("div", "estimate-empty", "当前激励期没有启用商品")); return; }
    const table = estimateEl("div", "estimate-products-table");
    const header = estimateEl("div", "estimate-product-header");
    for (const label of ["优先级", "商品名称", "卷烟条码", "工业企业", "本期分值", "当前库存", "目标消耗", "排序", "状态"]) {
      header.append(estimateEl("span", "", label));
    }
    table.append(header);
    let draggingId = null;
    products.forEach((product, index) => {
      const row = estimateEl("div", `estimate-product-row${product.enabled ? "" : " is-disabled"}`);
      row.dataset.productId = String(product.id);
      row.addEventListener("dragover", (e) => { if (readOnly || draggingId === null) return; e.preventDefault(); row.classList.add("is-drop-target"); });
      row.addEventListener("dragleave", () => row.classList.remove("is-drop-target"));
      row.addEventListener("drop", (e) => {
        if (readOnly) return;
        e.preventDefault(); row.classList.remove("is-drop-target");
        const sourceId = draggingId ?? Number(e.dataTransfer.getData("text/plain"));
        if (sourceId && Number(sourceId) !== Number(product.id)) reorderEstimateProduct(Number(sourceId), Number(product.id));
      });

      const priorityCell = estimateEl("div", "estimate-priority-cell");
      const handle = estimateEl("span", "estimate-drag-handle", "⋮⋮");
      handle.draggable = !readOnly;
      handle.title = "拖动调整优先级";
      handle.addEventListener("dragstart", (e) => {
        if (readOnly) return;
        draggingId = product.id; row.classList.add("is-dragging"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(product.id));
      });
      handle.addEventListener("dragend", () => {
        row.classList.remove("is-dragging");
        els.estimateProducts.querySelectorAll(".is-drop-target").forEach((n) => n.classList.remove("is-drop-target"));
        draggingId = null;
      });
      priorityCell.append(handle, estimateEl("span", "estimate-rank", `#${index + 1}`));
      row.append(priorityCell);

      const nameBox = estimateEl("div", "estimate-product-name");
      const nameStrong = estimateEl("strong", "", product.name);
      nameStrong.title = product.name || "";
      nameBox.append(nameStrong);
      row.append(nameBox);

      const codeCell = estimateEl("div", "estimate-product-code", product.barcode || "—");
      codeCell.title = product.inventory_code
        ? `条码：${product.barcode || "—"} · 库存编码：${product.inventory_code}`
        : `条码：${product.barcode || "—"}`;
      row.append(codeCell);

      const mfrCell = estimateEl("div", "estimate-product-mfr", product.manufacturer || "—");
      mfrCell.title = product.manufacturer || "—";
      row.append(mfrCell);

      const pointsBox = estimateEl("div", "estimate-row-center");
      const pointsLine = estimateEl("div", "estimate-inline-field");
      const pointsInput = document.createElement("input");
      pointsInput.type = "text"; pointsInput.inputMode = "numeric"; pointsInput.autocomplete = "off";
      pointsInput.className = "estimate-inline-input"; pointsInput.style.width = "62px";
      pointsInput.value = String(product.points ?? 0); pointsInput.disabled = readOnly;
      pointsInput.addEventListener("focus", () => pointsInput.select());
      pointsInput.addEventListener("change", () => {
        const value = Number(pointsInput.value.trim());
        if (!Number.isInteger(value) || value < 0) { toast("本期积分必须为非负整数", "error", 3600); pointsInput.value = String(product.points ?? 0); return; }
        if (value === Number(product.points)) return;
        pushEstimateUndo(); product.points = value; markEstimateDirty(); renderEstimateMatrix(); recalculateEstimate();
      });
      pointsLine.append(pointsInput, estimateEl("small", "", "分/条"));
      pointsBox.append(pointsLine);
      row.append(pointsBox);

      const stockBox = estimateEl("div", "estimate-row-center");
      stockBox.append(estimateEl("strong", "", `${formatEstimateBox(product.stock_box)} 箱`));
      stockBox.append(estimateEl("small", "", `${formatPoints(Math.round(Number(product.stock_carton || 0)))} 条`));
      row.append(stockBox);

      const targetBox = estimateEl("div", "estimate-row-center");
      const targetLine = estimateEl("div", "estimate-inline-field");
      const targetInput = document.createElement("input");
      targetInput.type = "text"; targetInput.inputMode = "decimal"; targetInput.autocomplete = "off";
      targetInput.className = "estimate-inline-input";
      targetInput.value = String(Number(product.target_box || 0).toFixed(3)); targetInput.disabled = readOnly;
      targetInput.addEventListener("focus", () => targetInput.select());
      targetInput.addEventListener("change", () => {
        const value = Number(targetInput.value.trim());
        if (!Number.isFinite(value) || value < 0) { toast("目标箱数不能为负数", "error", 3600); targetInput.value = String(Number(product.target_box || 0).toFixed(3)); return; }
        pushEstimateUndo();
        product.target_box = Math.round(value * 1000) / 1000;
        product.target_carton = Number((value * 250).toFixed(6));
        markEstimateDirty(); updateEstimateMatrixComputed(); recalculateEstimate();
      });
      targetLine.append(targetInput, estimateEl("small", "", "箱"));
      targetBox.append(targetLine);
      targetBox.append(estimateEl("small", "", `${formatPoints(Math.round(Number(product.target_carton || 0)))} 条`));
      row.append(targetBox);

      const moveBox = estimateEl("div", "estimate-move-group");
      const up = estimateEl("button", "", "↑"); up.type = "button"; up.title = "上移优先级"; up.disabled = readOnly || index === 0;
      up.addEventListener("click", () => { if (index > 0) reorderEstimateProduct(product.id, products[index - 1].id); });
      const down = estimateEl("button", "", "↓"); down.type = "button"; down.title = "下移优先级"; down.disabled = readOnly || index === products.length - 1;
      down.addEventListener("click", () => { if (index < products.length - 1) reorderEstimateProduct(product.id, products[index + 1].id); });
      moveBox.append(up, down);
      row.append(moveBox);

      const enableBox = estimateEl("div", "estimate-row-center");
      const enableBtn = estimateEl("button", `estimate-enable-btn ${product.enabled ? "is-on" : "is-off"}`, product.enabled ? "已启用" : "已停用");
      enableBtn.type = "button"; enableBtn.disabled = readOnly; enableBtn.title = "点击切换是否参与测算";
      enableBtn.addEventListener("click", () => {
        pushEstimateUndo(); product.enabled = !product.enabled; markEstimateDirty();
        renderEstimateProducts(); renderEstimateMatrix(); recalculateEstimate();
      });
      enableBox.append(enableBtn);
      row.append(enableBox);
      table.append(row);
    });
    els.estimateProducts.append(table);
  }

  function reorderEstimateProduct(sourceId, targetId) {
    if (estimateReadOnly()) return;
    const list = estimateOrderedProducts(true);
    const from = list.findIndex((p) => Number(p.id) === Number(sourceId));
    const to = list.findIndex((p) => Number(p.id) === Number(targetId));
    if (from < 0 || to < 0 || from === to) return;
    pushEstimateUndo();
    const [moved] = list.splice(from, 1);
    list.splice(to, 0, moved);
    list.forEach((item, idx) => { item.priority = idx + 1; item.sort_order = idx + 1; });
    estimateState.detail.products = list;
    markEstimateDirty();
    renderEstimateProducts(); renderEstimateMatrix(); recalculateEstimate();
  }

  function clearCapsForCustomPreset() {
    if (!estimateState.detail || estimateReadOnly()) return;
    pushEstimateUndo();
    for (const product of estimateState.detail.products || []) product.caps = (product.caps || []).map(() => 0);
    markEstimateDirty();
    renderEstimateMatrix();
    recalculateEstimate();
    toast("已选择自定义方案，并一键清空当前方案全部上限设定", "success", 3600);
  }

  function renderEstimatePresetPanel() {
    if (!els.estimatePresetOptions) return;
    els.estimatePresetOptions.replaceChildren();
    const readOnly = estimateReadOnly();
    const selectedKey = ESTIMATE_PRESETS.some((p) => p.key === estimateState.selectedPreset) ? estimateState.selectedPreset : "custom";
    estimateState.selectedPreset = selectedKey;
    const selected = ESTIMATE_PRESETS.find((p) => p.key === selectedKey);
    if (els.estimatePresetSelectedName) els.estimatePresetSelectedName.textContent = selected?.label || "";
    for (const preset of ESTIMATE_PRESETS) {
      const label = estimateEl("label", `estimate-preset-option${preset.key === selectedKey ? " is-selected" : ""}`);
      const radio = document.createElement("input");
      radio.type = "radio"; radio.name = "estimatePreset"; radio.value = preset.key; radio.checked = preset.key === selectedKey; radio.disabled = readOnly;
      radio.addEventListener("change", () => {
        if (!radio.checked) return;
        const previous = estimateState.selectedPreset;
        estimateState.selectedPreset = preset.key;
        renderEstimatePresetPanel();
        if (preset.key === "custom") clearCapsForCustomPreset();
        else if (previous === "custom" && !estimateState.dirty) updateEstimateControls();
        updateEstimateControls();
      });
      label.append(radio);
      label.append(estimateEl("strong", "", preset.label));
      const desc = estimateEl("p");
      appendEstimateTermText(desc, preset.desc);
      label.append(desc);
      els.estimatePresetOptions.append(label);
    }
    updateEstimateControls();
  }

  function renderEstimateMatrix() {
    els.estimateMatrixWrap.replaceChildren();
    if (!estimateState.detail) return;
    const products = estimateOrderedProducts(false);
    const tiers = estimateState.detail.tiers || [];
    if (!products.length || !tiers.length) { els.estimateMatrixWrap.append(estimateEl("div", "estimate-empty", "请先启用商品并配置积分区间")); return; }
    const readOnly = estimateReadOnly();
    const table = estimateEl("table", "estimate-matrix");
    table.style.minWidth = `${Math.max(680, 120 + products.length * 88 + 224)}px`;
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    headRow.append(estimateEl("th", "sticky-col", "积分段 / 客户"));
    products.forEach((product, index) => {
      const th = estimateEl("th");
      th.dataset.productId = String(product.id);
      const head = estimateEl("div", "estimate-product-head");
      const top = estimateEl("div", "estimate-product-head-top");
      top.append(estimateEl("b", "", String(index + 1)));
      top.append(estimateEl("strong", "", product.name));
      head.append(top);
      th.append(head);
      headRow.append(th);
    });
    const capSumTh = estimateEl("th", "estimate-matrix-sum-col estimate-matrix-sum-start", "当前总上限（条）");
    capSumTh.title = "主值：单户跨品规兑换上限合计（条/户）；小字：该积分段全体客户预计兑换总条数";
    headRow.append(capSumTh);
    const ptsSumTh = estimateEl("th", "estimate-matrix-sum-col", "总消耗积分");
    ptsSumTh.title = "主值：单户按当前上限全额兑换的政策消耗积分（分/户）；小字：该积分段全体客户预计实际消耗积分";
    headRow.append(ptsSumTh);
    thead.append(headRow);
    table.append(thead);

    const tbody = document.createElement("tbody");
    tiers.forEach((tier, tierIndex) => {
      const tierResult = estimateTierResult(tier.seq);
      const row = document.createElement("tr");
      const tierTd = estimateEl("td", "sticky-col");
      const tierCell = estimateEl("div", "estimate-tier-cell");
      tierCell.title = "点击查看该积分段汇总";
      tierCell.append(estimateEl("strong", "", tier.label));
      const tierCountEl = estimateEl(
        "small",
        "",
        `${formatPoints(tierResult?.customer_count ?? 0)} 户`
      );
      tierCountEl.dataset.tierCount = String(tier.seq);
      tierCell.append(tierCountEl);
      tierCell.addEventListener("click", () => {
        estimateState.activeTab = "tiers";
        estimateState.expandedTiers.add(tier.seq);
        toggleEstimatePanel("tabs", false);
        renderEstimateTab();
      });
      tierTd.append(tierCell);
      row.append(tierTd);
      for (const product of products) {
        const td = estimateEl("td");
        td.dataset.capProductId = String(product.id);
        td.dataset.capTierSeq = String(tier.seq);
        const input = document.createElement("input");
        input.type = "text"; input.inputMode = "numeric"; input.autocomplete = "off";
        input.className = "estimate-cap-input";
        input.value = String(Number(product.caps?.[tierIndex] ?? 0));
        input.disabled = readOnly;
        input.dataset.capInput = "true";
        input.dataset.productId = String(product.id);
        input.dataset.tierSeq = String(tier.seq);
        input.addEventListener("focus", () => {
          if (!input.dataset.undoPushed) { pushEstimateUndo(); input.dataset.undoPushed = "1"; }
          input.select();
        });
        input.addEventListener("input", () => {
          const raw = input.value.trim();
          const valid = /^\d+$/.test(raw);
          input.classList.toggle("is-invalid", !valid);
          if (!valid) return;
          product.caps = product.caps || [];
          product.caps[tierIndex] = Number(raw);
          markEstimateDirty();
          updateEstimateMatrixComputed();
          recalculateEstimate();
        });
        input.addEventListener("blur", () => {
          delete input.dataset.undoPushed;
          if (input.value.trim() === "") {
            input.value = "0";
            product.caps[tierIndex] = 0;
            input.classList.remove("is-invalid");
            markEstimateDirty();
            updateEstimateMatrixComputed();
            recalculateEstimate();
          }
        });
        input.addEventListener("keydown", (event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          const directionStep = event.shiftKey ? -1 : 1;
          const inputs = Array.from(els.estimateMatrixWrap.querySelectorAll(`input[data-product-id="${product.id}"]`));
          const next = inputs[inputs.indexOf(input) + directionStep];
          if (next) next.focus();
        });
        td.append(input);
        row.append(td);
      }
      const capSumTd = estimateEl("td", "estimate-matrix-sum-col estimate-matrix-sum-start");
      capSumTd.dataset.matrixTierSum = "caps";
      capSumTd.dataset.tierSeq = String(tier.seq);
      row.append(capSumTd);
      const ptsSumTd = estimateEl("td", "estimate-matrix-sum-col");
      ptsSumTd.dataset.matrixTierSum = "points";
      ptsSumTd.dataset.tierSeq = String(tier.seq);
      row.append(ptsSumTd);
      tbody.append(row);
    });
    table.append(tbody);

    const tfoot = document.createElement("tfoot");
    const demandRow = document.createElement("tr");
    demandRow.append(estimateEl("td", "sticky-col", "预计消耗（箱）"));
    for (const product of products) {
      const td = estimateEl("td");
      td.dataset.matrixFoot = "demand";
      td.dataset.productId = String(product.id);
      demandRow.append(td);
    }
    const demandTotalBoxTd = estimateEl("td", "estimate-matrix-sum-col estimate-matrix-sum-start");
    demandTotalBoxTd.dataset.matrixFootTotal = "demand-box";
    demandRow.append(demandTotalBoxTd);
    const demandTotalPtsTd = estimateEl("td", "estimate-matrix-sum-col");
    demandTotalPtsTd.dataset.matrixFootTotal = "used-points";
    demandRow.append(demandTotalPtsTd);
    tfoot.append(demandRow);

    const targetRow = estimateEl("tr", "estimate-matrix-target-row");
    targetRow.append(estimateEl("td", "sticky-col", "目标消耗（箱）"));
    for (const product of products) {
      const td = estimateEl("td");
      td.dataset.matrixFoot = "target";
      td.dataset.productId = String(product.id);
      targetRow.append(td);
    }
    const targetTotalBoxTd = estimateEl("td", "estimate-matrix-sum-col estimate-matrix-sum-start");
    targetTotalBoxTd.dataset.matrixFootTotal = "target-box";
    targetRow.append(targetTotalBoxTd);
    const targetAchieveTd = estimateEl("td", "estimate-matrix-sum-col");
    targetAchieveTd.dataset.matrixFootTotal = "target-achieve";
    targetRow.append(targetAchieveTd);
    tfoot.append(targetRow);

    table.append(tfoot);
    els.estimateMatrixWrap.append(table);
    updateEstimateMatrixComputed();
  }

  function openEstimateColumnPicker() {
    if (!estimateState.detail || estimateReadOnly()) return;
    const list = els.estimateColumnsList;
    if (!list) return;
    list.replaceChildren();
    const products = estimateOrderedProducts(false);
    if (!products.length) {
      toast("当前没有参与测算的商品列", "error", 3200);
      return;
    }
    if (els.estimateColumnsAll) els.estimateColumnsAll.checked = false;
    for (const product of products) {
      const label = estimateEl("label", "estimate-column-option");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = String(product.id);
      input.dataset.columnCheckbox = "true";
      const name = estimateEl("span", "", product.name);
      label.append(input, name);
      list.append(label);
    }
    els.estimateColumnsOverlay?.classList.remove("hidden");
  }

  function closeEstimateColumnPicker() {
    els.estimateColumnsOverlay?.classList.add("hidden");
  }

  function syncEstimateColumnAllCheckbox() {
    const boxes = Array.from(els.estimateColumnsList?.querySelectorAll("input[data-column-checkbox]") || []);
    if (els.estimateColumnsAll) {
      els.estimateColumnsAll.checked = boxes.length > 0 && boxes.every((box) => box.checked);
    }
  }

  function confirmEstimateColumnPicker() {
    if (!estimateState.detail || estimateReadOnly()) return;
    const boxes = Array.from(els.estimateColumnsList?.querySelectorAll("input[data-column-checkbox]") || []);
    const selectedIds = boxes.filter((box) => box.checked).map((box) => Number(box.value));
    if (!selectedIds.length) {
      toast("请至少选择一个需要清空上限的商品列", "error", 3200);
      return;
    }
    pushEstimateUndo();
    for (const product of estimateState.detail.products || []) {
      if (selectedIds.includes(Number(product.id))) {
        product.caps = (product.caps || []).map(() => 0);
      }
    }
    markEstimateDirty();
    closeEstimateColumnPicker();
    renderEstimateMatrix();
    recalculateEstimate();
    toast(`已清空 ${selectedIds.length} 个商品列的上限`, "success", 3200);
  }

  function updateEstimateMatrixComputed() {
    if (!estimateState.detail) return;
    const products = estimateOrderedProducts(false);
    const tiers = estimateState.detail.tiers || [];
    for (const tier of tiers) {
      const countEl = els.estimateMatrixWrap.querySelector(
        `[data-tier-count="${tier.seq}"]`
      );
      const tierResult = estimateTierResult(tier.seq);
      if (countEl && tierResult) {
        countEl.textContent = `${formatPoints(tierResult.customer_count ?? 0)} 户`;
      }
    }
    const maxCaps = new Map();
    for (const product of products) maxCaps.set(Number(product.id), Math.max(1, ...(product.caps || []).map((v) => Number(v || 0))));
    for (const product of products) {
      const pid = Number(product.id);
      const maxCap = maxCaps.get(pid) || 1;
      for (const tier of tiers) {
        const cell = els.estimateMatrixWrap.querySelector(`td[data-cap-product-id="${pid}"][data-cap-tier-seq="${tier.seq}"]`);
        if (!cell) continue;
        const input = cell.querySelector("input");
        const cap = Number(input?.value || 0);
        cell.classList.remove("cap-heat-1", "cap-heat-2", "cap-heat-3");
        if (cap > 0) {
          const ratio = cap / maxCap;
          cell.classList.add(ratio > 0.66 ? "cap-heat-3" : ratio > 0.33 ? "cap-heat-2" : "cap-heat-1");
        }
        const tp = estimateTierProductResult(tier.seq, pid);
        if (input) input.title = `单户政策使用积分：${formatPoints((product.points || 0) * cap)} 分\n段内需求：${formatPoints(tp?.demand_units ?? 0)} 条\n段内使用积分：${formatPoints(tp?.used_points ?? 0)} 分`;
      }
    }
    tiers.forEach((tier, tierIndex) => {
      let policyCaps = 0;
      let policyPoints = 0;
      for (const product of products) {
        const cap = Math.max(0, Number(product.caps?.[tierIndex] ?? 0) || 0);
        policyCaps += cap;
        policyPoints += cap * Number(product.points || 0);
      }
      const tierResult = estimateTierResult(tier.seq);
      const capCell = els.estimateMatrixWrap.querySelector(`[data-matrix-tier-sum="caps"][data-tier-seq="${tier.seq}"]`);
      if (capCell) {
        capCell.replaceChildren();
        const wrap = estimateEl("div", "estimate-matrix-sum-cell");
        wrap.append(estimateEl("strong", "", `${formatPoints(policyCaps)} 条/户`));
        if (tierResult) {
          wrap.append(estimateEl("small", "", `全段 ${formatPoints(tierResult.total_demand_units ?? 0)} 条`));
        }
        capCell.append(wrap);
      }
      const ptsCell = els.estimateMatrixWrap.querySelector(`[data-matrix-tier-sum="points"][data-tier-seq="${tier.seq}"]`);
      if (ptsCell) {
        ptsCell.replaceChildren();
        const wrap = estimateEl("div", "estimate-matrix-sum-cell");
        wrap.append(estimateEl("strong", "", `${formatPoints(policyPoints)} 分`));
        if (tierResult) {
          wrap.append(estimateEl("small", "", `全段 ${formatPoints(tierResult.total_used_points ?? 0)} 分`));
        }
        ptsCell.append(wrap);
      }
    });

    for (const cell of els.estimateMatrixWrap.querySelectorAll('[data-matrix-foot="demand"]')) {
      const pid = Number(cell.dataset.productId);
      const result = estimateProductResult(pid);
      cell.replaceChildren();
      if (!result) { cell.textContent = "—"; continue; }
      const wrap = estimateEl("div", "estimate-foot-cell");
      wrap.append(estimateEl("strong", "", formatEstimateBox(result.demand_box)));
      if (result.target_achievement !== null && result.target_achievement !== undefined) {
        const small = estimateEl("small", "", `达成 ${formatShare(result.target_achievement)}`);
        small.style.color = result.demand_units > result.target_carton + 0.001 ? "var(--red)" : result.target_achievement >= 90 ? "var(--green)" : "var(--amber)";
        wrap.append(small);
      }
      cell.append(wrap);
    }

    let totalTargetBox = 0;
    let totalTargetCarton = 0;
    for (const cell of els.estimateMatrixWrap.querySelectorAll('[data-matrix-foot="target"]')) {
      const pid = Number(cell.dataset.productId);
      const product = estimateProductById(pid);
      const targetBox = Number(product?.target_box || 0);
      const targetCarton = Number(product?.target_carton || 0);
      totalTargetBox += targetBox;
      totalTargetCarton += targetCarton;
      cell.replaceChildren();
      const wrap = estimateEl("div", "estimate-foot-cell");
      wrap.append(estimateEl("strong", "", formatEstimateBox(targetBox)));
      wrap.append(estimateEl("small", "", `${formatPoints(Math.round(targetCarton))} 条`));
      cell.append(wrap);
    }

    const summary = estimateState.result?.summary;
    const demandTotalBoxEl = els.estimateMatrixWrap.querySelector('[data-matrix-foot-total="demand-box"]');
    if (demandTotalBoxEl) {
      demandTotalBoxEl.replaceChildren();
      const wrap = estimateEl("div", "estimate-foot-cell");
      wrap.append(estimateEl("strong", "", summary ? `${formatEstimateBox(summary.total_demand_box)} 箱` : "—"));
      if (summary) wrap.append(estimateEl("small", "", `${formatPoints(summary.total_demand_units ?? 0)} 条`));
      demandTotalBoxEl.append(wrap);
    }
    const usedPtsTotalEl = els.estimateMatrixWrap.querySelector('[data-matrix-foot-total="used-points"]');
    if (usedPtsTotalEl) {
      usedPtsTotalEl.replaceChildren();
      const wrap = estimateEl("div", "estimate-foot-cell");
      wrap.append(estimateEl("strong", "", summary ? `${formatPoints(summary.total_used_points ?? 0)} 分` : "—"));
      if (summary) wrap.append(estimateEl("small", "", `使用率 ${formatShare(summary.usage_rate)}`));
      usedPtsTotalEl.append(wrap);
    }
    const targetTotalBoxEl = els.estimateMatrixWrap.querySelector('[data-matrix-foot-total="target-box"]');
    if (targetTotalBoxEl) {
      targetTotalBoxEl.replaceChildren();
      const wrap = estimateEl("div", "estimate-foot-cell");
      wrap.append(estimateEl("strong", "", `${formatEstimateBox(totalTargetBox)} 箱`));
      wrap.append(estimateEl("small", "", `${formatPoints(Math.round(totalTargetCarton))} 条`));
      targetTotalBoxEl.append(wrap);
    }
    const targetAchieveEl = els.estimateMatrixWrap.querySelector('[data-matrix-foot-total="target-achieve"]');
    if (targetAchieveEl) {
      targetAchieveEl.replaceChildren();
      const wrap = estimateEl("div", "estimate-foot-cell");
      const ach = summary?.target_achievement;
      wrap.append(estimateEl("strong", "", ach === null || ach === undefined ? "—" : formatShare(ach)));
      wrap.append(estimateEl("small", "", "总体目标占比"));
      targetAchieveEl.append(wrap);
    }
  }

  function renderEstimateNotice() {
    if (!els.estimateNotice) return;
    els.estimateNotice.replaceChildren();
    const warnings = estimateState.result?.warnings || [];
    const important = warnings.filter((w) => w.level !== "info");
    if (!important.length) { els.estimateNotice.classList.add("hidden"); return; }
    els.estimateNotice.classList.remove("hidden");
    els.estimateNotice.classList.toggle("is-warn", !important.some((w) => w.level === "danger"));
    const span = estimateEl("span");
    important.slice(0, 2).forEach((w, index) => {
      if (index > 0) span.append(document.createTextNode("　"));
      span.append(document.createTextNode(`• ${w.message}`));
    });
    if (important.length > 2) span.append(document.createTextNode(`　等共 ${important.length} 条预警`));
    els.estimateNotice.append(span);
    const btn = estimateEl("button", "", "查看全部预警");
    btn.type = "button";
    btn.addEventListener("click", () => {
      estimateState.activeTab = "warnings";
      toggleEstimatePanel("tabs", false);
      renderEstimateTab();
    });
    els.estimateNotice.append(btn);
  }

  function updateEstimateScenarioSummary(detail) {
    if (!detail) return;
    const entry = estimateState.scenarios.find((item) => Number(item.id) === Number(detail.id));
    if (entry) { entry.name = detail.name; entry.status = detail.status; entry.revision = detail.revision; entry.updated_at = detail.updated_at; }
  }

  function renderEstimateAll() {
    renderEstimateHeader(); renderEstimateEmptyState(); renderEstimateSummary();
    renderEstimateProducts(); renderEstimateMatrix(); renderEstimateNotice();
    renderEstimateTab(); updateEstimateControls(); applyEstimateCollapsedPanels();
  }

  function scheduleEstimateRecalc() {
    if (estimateState.calcTimer) clearTimeout(estimateState.calcTimer);
    estimateState.calcTimer = setTimeout(() => { estimateState.calcTimer = null; recalculateEstimate(true); }, 280);
  }

  async function recalculateEstimate(immediate = false) {
    const detail = estimateState.detail;
    if (!detail) return;
    if (!immediate) { scheduleEstimateRecalc(); return; }
    const seq = ++estimateState.calcSeq;
    estimateState.calculating = true;
    updateEstimateCalcState();
    try {
      const result = await api(`/api/point-estimate/scenarios/${detail.id}/calculate`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(estimateConfigPayload()),
      });
      if (seq !== estimateState.calcSeq || state.module !== "estimate" || Number(estimateState.detail?.id) !== Number(detail.id)) return;
      estimateState.result = result;
      estimateState.calculating = false;
      renderEstimateSummary(); renderEstimateProducts(); updateEstimateMatrixComputed();
      renderEstimateNotice(); renderEstimateTab(); updateEstimateCalcState(); updateEstimateControls();
      if (estimateState.activeTab === "customers") loadEstimateCustomers();
    } catch (error) {
      estimateState.calculating = false;
      updateEstimateCalcState();
      toast(error.message, "error", 5200);
    }
  }

  async function loadEstimateContext(cycleId = null, preferredScenarioId = null) {
    const seq = ++estimateState.contextSeq;
    try {
      const params = new URLSearchParams();
      if (cycleId) params.set("cycle_id", String(cycleId));
      const context = await api(`/api/point-estimate/context${params.toString() ? `?${params.toString()}` : ""}`);
      if (seq !== estimateState.contextSeq || state.module !== "estimate") return;
      estimateState.context = context;
      estimateState.cycles = context.cycles || [];
      estimateState.cycleId = context.cycle?.id || null;
      estimateState.scenarios = context.scenarios || [];
      const targetId = preferredScenarioId || (estimateState.scenarios[0]?.id ?? null);
      if (targetId) await loadEstimateScenario(targetId);
      else {
        estimateState.detail = null; estimateState.result = null; estimateState.dirty = false; estimateState.undoStack = []; estimateState.preset = null;
        renderEstimateAll();
      }
    } catch (error) {
      if (seq === estimateState.contextSeq) {
        toast(error.message, "error", 5600);
        estimateState.detail = null; estimateState.result = null; renderEstimateAll();
      }
    }
  }

  async function loadEstimateScenario(scenarioId) {
    try {
      const detail = await api(`/api/point-estimate/scenarios/${scenarioId}`);
      if (state.module !== "estimate") return;
      estimateState.detail = detail;
      estimateState.detail.guard = detail.guard || { retention_ratio: 0.25, min_units: 1 };
      estimateState.result = null; estimateState.dirty = false; estimateState.undoStack = []; estimateState.preset = null;
      estimateState.activeTab = "products"; estimateState.expandedTiers = new Set();
      estimateState.selectedPreset = "custom";
      estimateState.customers = { ...estimateState.customers, search: "", tierSeq: "", district: "", status: "all", page: 1, pageSize: estimateState.customers.pageSize || 50, data: null, loading: false, searchTimer: null };
      renderEstimateAll();
      await recalculateEstimate(true);
    } catch (error) { toast(error.message, "error", 5600); }
  }

  async function createEstimateScenario() {
    if (estimateState.creating) return;
    if (!estimateState.context?.can_create) { toast("当前周期数据源尚未就绪，无法新建方案", "error", 4200); return; }
    estimateState.creating = true;
    updateEstimateControls();
    try {
      const detail = await api("/api/point-estimate/scenarios", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ cycle_id: estimateState.cycleId, name: `${estimateState.context?.cycle?.label || ""} 积分测算` }) });
      await loadEstimateContext(detail.cycle_id, detail.id);
      toast(`已新建方案「${detail.name}」`, "success", 3600);
    } catch (error) { toast(error.message, "error", 5600); }
    finally { estimateState.creating = false; updateEstimateControls(); }
  }

  async function saveEstimate(options = {}) {
    const detail = estimateState.detail;
    if (!detail || estimateState.saving || estimateReadOnly()) {
      if (estimateReadOnly() && !options.silent) toast("已定稿方案只读，请先复制方案再修改", "error", 4200);
      return false;
    }
    estimateState.saving = true; updateEstimateControls();
    try {
      const payload = estimateConfigPayload();
      payload.name = els.estimateNameInput?.value.trim() || detail.name || "积分测算方案";
      payload.base_revision = detail.revision;
      const saved = await api(`/api/point-estimate/scenarios/${detail.id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      estimateState.detail = saved;
      estimateState.detail.guard = saved.guard || { retention_ratio: 0.25, min_units: 1 };
      updateEstimateScenarioSummary(saved);
      estimateState.dirty = false; estimateState.undoStack = [];
      renderEstimateHeader(); renderEstimateProducts(); renderEstimateMatrix(); updateEstimateControls();
      await recalculateEstimate(true);
      if (!options.silent || options.message) toast(options.message || `方案已保存（第 ${saved.revision} 版）`, "success", 3600);
      return true;
    } catch (error) { toast(error.message, "error", 6200); return false; }
    finally { estimateState.saving = false; updateEstimateControls(); }
  }

  function confirmEstimateScenario() {
    const detail = estimateState.detail;
    if (!detail) return;
    openConfirm({
      title: "定稿积分测算方案", text: `定稿后方案「${detail.name}」将只读，不能继续修改上限；需要调整时可复制方案。`, confirmLabel: "确认定稿", danger: false,
      action: async () => {
        try {
          if (estimateState.dirty) { const saved = await saveEstimate({ silent: true }); if (!saved) return; }
          const confirmed = await api(`/api/point-estimate/scenarios/${detail.id}/confirm`, { method: "POST" });
          estimateState.detail = confirmed; estimateState.detail.guard = confirmed.guard || { retention_ratio: 0.25, min_units: 1 };
          updateEstimateScenarioSummary(confirmed); estimateState.dirty = false; renderEstimateAll();
          toast("方案已定稿，当前为只读状态", "success", 3800);
        } catch (error) { toast(error.message, "error", 5600); }
      },
    });
  }

  async function duplicateEstimateScenario() {
    const detail = estimateState.detail;
    if (!detail) return;
    try {
      const created = await api(`/api/point-estimate/scenarios/${detail.id}/duplicate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: `${detail.name} 副本` }) });
      await loadEstimateContext(created.cycle_id, created.id);
      toast("已复制方案", "success", 3200);
    } catch (error) { toast(error.message, "error", 5600); }
  }

  function deleteEstimateScenario() {
    const detail = estimateState.detail;
    if (!detail) return;
    openConfirm({
      title: "删除积分测算方案", text: `将删除方案「${detail.name}」及其上限矩阵，删除后无法恢复。`, confirmLabel: "确认删除", danger: true,
      action: async () => {
        try {
          await api(`/api/point-estimate/scenarios/${detail.id}`, { method: "DELETE" });
          estimateState.detail = null; estimateState.result = null; estimateState.dirty = false;
          await loadEstimateContext(estimateState.cycleId);
          toast("方案已删除", "success", 3200);
        } catch (error) { toast(error.message, "error", 5600); }
      },
    });
  }

  async function refreshEstimateSource() {
    const detail = estimateState.detail;
    if (!detail) return;
    try {
      const updated = await api(`/api/point-estimate/scenarios/${detail.id}/refresh-source`, { method: "POST" });
      estimateState.detail = updated; estimateState.detail.guard = updated.guard || { retention_ratio: 0.25, min_units: 1 };
      updateEstimateScenarioSummary(updated); estimateState.dirty = false; estimateState.undoStack = [];
      renderEstimateAll(); await recalculateEstimate(true);
      toast("已按当前周期最新数据源刷新方案", "success", 3800);
    } catch (error) { toast(error.message, "error", 5600); }
  }

  function syncEstimatePriority() {
    const detail = estimateState.detail;
    if (!detail) return;
    openConfirm({
      title: "同步优先级回激励商品积分", text: "将把当前方案中已启用商品的优先级顺序写入对应激励期的优先级与排序字段。", confirmLabel: "确认同步", danger: false,
      action: async () => {
        try {
          if (estimateState.dirty) { const saved = await saveEstimate({ silent: true }); if (!saved) return; }
          const updated = await api(`/api/point-estimate/scenarios/${detail.id}/sync-priority`, { method: "POST" });
          estimateState.detail = updated; estimateState.detail.guard = updated.guard || { retention_ratio: 0.25, min_units: 1 };
          updateEstimateScenarioSummary(updated); estimateState.dirty = false; renderEstimateAll();
          toast("优先级已同步回激励商品积分", "success", 3800);
        } catch (error) { toast(error.message, "error", 5600); }
      },
    });
  }

  function renderMissingInnerCodeWarning(container, items) {
    if (!container) return;
    container.replaceChildren();
    if (!items || !items.length) {
      container.classList.add("hidden");
      return;
    }
    const heading = document.createElement("strong");
    heading.textContent = `提醒：有 ${items.length} 个商品缺失商品内码，确认导出后对应内码单元格将留空`;
    const list = document.createElement("ul");
    const limit = 20;
    for (const item of items.slice(0, limit)) {
      const li = document.createElement("li");
      li.textContent = `${item.name || "未命名商品"}${item.code ? `（编码：${item.code}）` : ""}`;
      list.append(li);
    }
    if (items.length > limit) {
      const more = document.createElement("li");
      more.textContent = `…其余 ${items.length - limit} 个未展开`;
      list.append(more);
    }
    container.append(heading, list);
    container.classList.remove("hidden");
  }

  function currentEstimateExportMode() {
    const checked = document.querySelector("input[name='estimateExportMode']:checked");
    return checked ? checked.value : "standard";
  }

  function closeEstimateExportModal() {
    els.estimateExportOverlay?.classList.add("hidden");
  }

  function syncEstimateExportAllCheckbox() {
    const mode = currentEstimateExportMode();
    if (mode === "consume_template") {
      if (els.estimateExportConfirm) {
        els.estimateExportConfirm.disabled = false;
      }
      return;
    }
    const boxes = Array.from(els.estimateExportList?.querySelectorAll("input[data-export-sheet]") || []);
    if (els.estimateExportAll) {
      els.estimateExportAll.checked = boxes.length > 0 && boxes.every((box) => box.checked);
    }
    if (els.estimateExportConfirm) {
      els.estimateExportConfirm.disabled = !boxes.some((box) => box.checked);
    }
  }

  async function loadEstimateTemplatePreview() {
    const detail = estimateState.detail;
    if (!detail || !els.estimateTemplateSummary) return;
    els.estimateTemplateSummary.textContent = "正在加载消费活动模板预览…";
    renderMissingInnerCodeWarning(els.estimateTemplateWarning, []);
    try {
      const preview = await api(`/api/point-estimate/scenarios/${detail.id}/export-template-preview`);
      const tierLabels = (preview.tiers || []).map((t) => t.label).join("、");
      els.estimateTemplateSummary.textContent =
        `将导出已启用商品 ${preview.enabled_product_count} 个 × 积分区间 ${(preview.tiers || []).length} 段（共 ${preview.enabled_product_count * (preview.tiers || []).length} 行）：${tierLabels || "暂无区间"}。`;
      renderMissingInnerCodeWarning(els.estimateTemplateWarning, preview.missing_inner_code_items || []);
    } catch (error) {
      els.estimateTemplateSummary.textContent = `预览加载失败：${error.message}`;
    }
  }

  function syncEstimateExportModeUI() {
    const mode = currentEstimateExportMode();
    const isTemplate = mode === "consume_template";
    els.estimateStandardExportSection?.classList.toggle("hidden", isTemplate);
    els.estimateTemplateExportSection?.classList.toggle("hidden", !isTemplate);
    syncEstimateExportAllCheckbox();
    if (isTemplate) {
      loadEstimateTemplatePreview();
    }
  }

  function openEstimateExportModal() {
    if (!estimateState.detail || !els.estimateExportOverlay || !els.estimateExportList) return;
    const defaultRadio = document.querySelector("input[name='estimateExportMode'][value='standard']");
    if (defaultRadio) defaultRadio.checked = true;
    els.estimateExportList.replaceChildren();
    for (const sheet of ESTIMATE_EXPORT_SHEETS) {
      const label = estimateEl("label", "estimate-export-option");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = sheet.key;
      input.checked = Boolean(sheet.defaultChecked);
      input.dataset.exportSheet = "true";
      const body = estimateEl("div", "estimate-export-option-body");
      body.append(estimateEl("strong", "", sheet.label));
      body.append(estimateEl("small", "", sheet.desc));
      label.append(input, body);
      els.estimateExportList.append(label);
    }
    syncEstimateExportModeUI();
    els.estimateExportOverlay.classList.remove("hidden");
  }

  async function confirmEstimateExport() {
    const detail = estimateState.detail;
    if (!detail) return;
    const mode = currentEstimateExportMode();
    if (mode === "consume_template") {
      closeEstimateExportModal();
      if (estimateState.dirty) {
        const saved = await saveEstimate({ silent: true });
        if (!saved) return;
      }
      window.location.href = `/api/point-estimate/scenarios/${detail.id}/export?mode=consume_template`;
      toast("正在按「消费活动-导入模板」生成 Excel…", "success", 3400);
      return;
    }
    const boxes = Array.from(els.estimateExportList?.querySelectorAll("input[data-export-sheet]") || []);
    const selected = boxes.filter((box) => box.checked).map((box) => box.value);
    if (!selected.length) {
      toast("请至少选择一个要导出的面板", "error", 3200);
      return;
    }
    closeEstimateExportModal();
    if (estimateState.dirty) {
      const saved = await saveEstimate({ silent: true });
      if (!saved) return;
    }
    const params = new URLSearchParams({ sheets: selected.join(",") });
    window.location.href = `/api/point-estimate/scenarios/${detail.id}/export?${params.toString()}`;
    toast(`正在生成积分测算 Excel（已选 ${selected.length} 个面板）…`, "success", 3400);
  }

  async function exportEstimateScenario() {
    if (!estimateState.detail) return;
    openEstimateExportModal();
  }

  function currentPointsExportMode() {
    const checked = document.querySelector("input[name='pointsExportMode']:checked");
    return checked ? checked.value : "browse";
  }

  function closePointsExportModal() {
    els.pointsExportOverlay?.classList.add("hidden");
  }

  async function loadPointsTemplatePreview() {
    if (!pointsState.activeVersionId || !els.pointsTemplateSummary) return;
    els.pointsTemplateSummary.textContent = "正在加载模板预览…";
    renderMissingInnerCodeWarning(els.pointsTemplateWarning, []);
    const params = new URLSearchParams();
    if (
      (pointsState.mode === "history" || pointsState.viewingSmallVersion) &&
      pointsState.currentSmallVersion
    ) {
      params.set("small_version_id", String(pointsState.currentSmallVersion.id));
    }
    const qs = params.toString();
    try {
      const preview = await api(
        `/api/product-points/versions/${pointsState.activeVersionId}/export-preview${qs ? `?${qs}` : ""}`
      );
      if (els.pointsExportCardCode && !els.pointsExportCardCode.value.trim()) {
        els.pointsExportCardCode.value = preview.default_card_code || "AHJFK3416";
      }
      if (els.pointsExportCardName && !els.pointsExportCardName.value.trim()) {
        els.pointsExportCardName.value = preview.default_card_name || "徽韵香积分卡";
      }
      els.pointsTemplateSummary.textContent =
        `将导出已启用且本期积分 > 0 的商品共 ${preview.eligible_count} 条。`;
      renderMissingInnerCodeWarning(els.pointsTemplateWarning, preview.missing_inner_code_items || []);
    } catch (error) {
      els.pointsTemplateSummary.textContent = `预览加载失败：${error.message}`;
    }
  }

  function syncPointsExportModeUI() {
    const isTemplate = currentPointsExportMode() === "template";
    els.pointsTemplateExportSection?.classList.toggle("hidden", !isTemplate);
    if (isTemplate) {
      loadPointsTemplatePreview();
    }
  }

  function openPointsExportModal() {
    if (!pointsState.activeVersionId || !els.pointsExportOverlay) return;
    const defaultRadio = document.querySelector("input[name='pointsExportMode'][value='browse']");
    if (defaultRadio) defaultRadio.checked = true;
    if (els.pointsExportCardCode) els.pointsExportCardCode.value = "AHJFK3416";
    if (els.pointsExportCardName) els.pointsExportCardName.value = "徽韵香积分卡";
    syncPointsExportModeUI();
    els.pointsExportOverlay.classList.remove("hidden");
  }

  function confirmPointsExport() {
    const baseUrl = pointsExportUrl();
    if (!baseUrl) return;
    const mode = currentPointsExportMode();
    closePointsExportModal();
    if (mode === "template") {
      const sep = baseUrl.includes("?") ? "&" : "?";
      const params = new URLSearchParams({
        mode: "template",
        card_code: (els.pointsExportCardCode?.value || "").trim() || "AHJFK3416",
        card_name: (els.pointsExportCardName?.value || "").trim() || "徽韵香积分卡",
      });
      window.location.href = `${baseUrl}${sep}${params.toString()}`;
      toast("正在按「积分产生活动-导入模板」生成 Excel…", "success", 3400);
      return;
    }
    window.location.href = baseUrl;
    toast("正在生成 Excel 文件…", "success", 2600);
  }

  function undoEstimate() {
    const text = estimateState.undoStack.pop();
    if (!text || !estimateState.detail) return;
    try {
      const snap = JSON.parse(text);
      const map = new Map((estimateState.detail.products || []).map((p) => [Number(p.id), p]));
      for (const item of snap.products || []) { const p = map.get(Number(item.id)); if (p) Object.assign(p, item); }
      estimateState.detail.guard = snap.guard || estimateState.detail.guard;
      if (snap.name !== undefined) { estimateState.detail.name = snap.name; if (els.estimateNameInput) els.estimateNameInput.value = snap.name; }
      estimateState.detail.products = estimateOrderedProducts(true);
      estimateState.dirty = true;
      renderEstimateProducts(); renderEstimateMatrix(); updateEstimateControls(); recalculateEstimate();
    } catch { /* ignore */ }
  }

  function clearEstimateCaps() {
    if (!estimateState.detail || estimateReadOnly()) return;
    openConfirm({
      title: "清空上限矩阵", text: "将把当前方案所有商品、所有积分段的兑换上限清零。", confirmLabel: "确认清空", danger: true,
      action: () => {
        pushEstimateUndo();
        for (const p of estimateState.detail.products || []) p.caps = (p.caps || []).map(() => 0);
        markEstimateDirty(); renderEstimateMatrix(); recalculateEstimate();
      },
    });
  }

  async function runEstimatePreset(presetKey) {
    const detail = estimateState.detail;
    if (!detail || estimateState.presetLoading || estimateReadOnly() || presetKey === "custom") return;
    estimateState.presetLoading = true; updateEstimateControls();
    try {
      const preset = await api(`/api/point-estimate/scenarios/${detail.id}/presets/${presetKey}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(estimateConfigPayload()) });
      estimateState.preset = preset;
      showEstimatePresetModal(preset);
    } catch (error) { toast(error.message, "error", 5600); }
    finally { estimateState.presetLoading = false; updateEstimateControls(); }
  }

  function showEstimatePresetModal(preset) {
    els.estimatePresetTitle.textContent = `${preset.label} · 候选预览`;
    els.estimatePresetDesc.textContent = "";
    appendEstimateTermText(els.estimatePresetDesc, preset.note || preset.description || "");
    els.estimatePresetSummary.replaceChildren();
    const s = preset.result?.summary || {};
    const guardOk = (preset.result?.tiers || []).every((t) => t.last_guard_ok);
    const metrics = [
      ["预计需求", `${formatEstimateBox(s.total_demand_box)} 箱`],
      ["目标达成", s.target_achievement === null || s.target_achievement === undefined ? "—" : formatShare(s.target_achievement)],
      ["预计使用积分", formatPoints(s.total_used_points)],
      ["剩余积分", formatPoints(s.remaining_points)],
      ["末位保底", guardOk ? "全部达标" : "存在不足"],
      ["上限变更格数", `${preset.change_count ?? 0} 格`],
    ];
    for (const [label, value] of metrics) {
      const box = estimateEl("div", "preset-metric");
      box.append(estimateEl("span", "", label)); box.append(estimateEl("strong", "", value));
      els.estimatePresetSummary.append(box);
    }
    els.estimatePresetChanges.replaceChildren();
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headRow = document.createElement("tr");
    for (const label of ["商品", "上限变更明细（当前 → 候选）", "预计需求（箱）", "目标达成率"]) headRow.append(estimateEl("th", label === "商品" ? "" : "num", label));
    head.append(headRow); table.append(head);
    const body = estimateEl("tbody");
    const resultMap = new Map((preset.result?.products || []).map((p) => [Number(p.id), p]));
    for (const item of preset.caps || []) {
      const product = estimateProductById(item.product_id);
      const currentCaps = product?.caps || [];
      const nextCaps = item.caps || [];
      const tiers = estimateState.detail?.tiers || [];
      const changed = tiers.map((tier, idx) => {
        const before = Number(currentCaps[idx] || 0), after = Number(nextCaps[idx] || 0);
        return before === after ? null : `${tier.label}：${before} → ${after}`;
      }).filter(Boolean);
      const result = resultMap.get(Number(item.product_id));
      const row = document.createElement("tr");
      row.append(estimateEl("td", "", product?.name || item.name || "—"));
      row.append(estimateEl("td", "", changed.length ? changed.join("；") : "无变化"));
      row.append(estimateEl("td", "num", result ? formatEstimateBox(result.demand_box) : "—"));
      row.append(estimateEl("td", "num", result && result.target_achievement !== null && result.target_achievement !== undefined ? formatShare(result.target_achievement) : "—"));
      body.append(row);
    }
    table.append(body);
    els.estimatePresetChanges.append(table);
    els.estimatePresetOverlay.classList.remove("hidden");
  }

  function applyEstimatePreset() {
    const preset = estimateState.preset;
    if (!preset || !estimateState.detail) return;
    pushEstimateUndo();
    estimateState.detail.guard = { ...preset.guard };
    for (const item of preset.caps || []) {
      const product = estimateProductById(item.product_id);
      if (product) product.caps = [...(item.caps || [])];
    }
    markEstimateDirty(); closeEstimatePresetModal();
    renderEstimateProducts(); renderEstimateMatrix(); recalculateEstimate();
    toast("已应用预设为草稿，可继续微调后保存", "success", 4200);
  }

  function renderEstimateTab() {
    for (const button of els.estimateTabs || []) {
      const active = button.dataset.estimateTab === estimateState.activeTab;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    }
    updateEstimateCollapsedMeta();
    if (!estimateState.detail) { els.estimateTabContent.replaceChildren(); return; }
    if (estimateState.activeTab === "customers") renderEstimateCustomersTab();
    else if (estimateState.activeTab === "tiers") renderEstimateTiersTab();
    else if (estimateState.activeTab === "warnings") renderEstimateWarningsTab();
    else renderEstimateProductsTab();
  }

  function makeEstimateTh(label, numeric = false) {
    const th = estimateEl("th", numeric ? "num" : "");
    appendEstimateTermText(th, label);
    return th;
  }

  function renderEstimateProductsTab() {
    els.estimateTabContent.replaceChildren();
    const products = estimateState.result?.products || [];
    if (!products.length) { els.estimateTabContent.append(estimateEl("div", "estimate-empty", "暂无商品测算结果")); return; }
    const scroll = estimateEl("div", "estimate-table-scroll");
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headerRow = document.createElement("tr");
    const columns = [
      ["商品名称", false],
      ["预计需求（箱/条）", true],
      ["目标（箱/条）", true],
      ["库存（箱/条）", true],
      ["预计占比目标%", true],
      ["预计占比库存%", true],
      ["使用积分", true],
      ["使用占比", true],
      ["单规格全仓需求（箱/条）", true],
    ];
    for (const [label, numeric] of columns) headerRow.append(makeEstimateTh(label, numeric));
    head.append(headerRow); table.append(head);
    const body = estimateEl("tbody");
    let totalDemandUnits = 0;
    let totalDemandBox = 0;
    let totalTargetBox = 0;
    let totalTargetCarton = 0;
    let totalStockBox = 0;
    let totalStockCarton = 0;
    let totalUsedPoints = 0;
    for (const p of products) {
      const demandUnits = Number(p.demand_units || 0);
      const demandBox = Number(p.demand_box || 0);
      const targetBox = Number(p.target_box || 0);
      const targetCarton = Number(p.target_carton || 0);
      const stockBox = Number(p.stock_box || 0);
      const stockCarton = Number(p.stock_carton || 0);
      const usedPoints = Number(p.used_points || 0);
      totalDemandUnits += demandUnits;
      totalDemandBox += demandBox;
      totalTargetBox += targetBox;
      totalTargetCarton += targetCarton;
      totalStockBox += stockBox;
      totalStockCarton += stockCarton;
      totalUsedPoints += usedPoints;
      const targetRatio = p.target_achievement;
      const stockRatio = p.coverage_rate;
      const row = document.createElement("tr");
      row.append(estimateEl("td", "", p.name));
      row.append(estimateEl("td", "num", `${formatEstimateBox(demandBox)} 箱 / ${formatPoints(demandUnits)} 条`));
      row.append(estimateEl("td", "num", `${formatEstimateBox(targetBox)} 箱 / ${formatPoints(Math.round(targetCarton))} 条`));
      row.append(estimateEl("td", "num", `${formatEstimateBox(stockBox)} 箱 / ${formatPoints(Math.round(stockCarton))} 条`));
      const targetRatioTd = estimateEl("td", "num", targetRatio === null || targetRatio === undefined ? "—" : formatShare(targetRatio));
      if (targetRatio !== null && targetRatio !== undefined) {
        if (targetRatio > 100.01) targetRatioTd.classList.add("is-ratio-over");
        else if (targetRatio >= 90) targetRatioTd.classList.add("is-ratio-good");
      }
      row.append(targetRatioTd);
      const stockRatioTd = estimateEl("td", "num", stockRatio === null || stockRatio === undefined ? "—" : formatShare(stockRatio));
      if (stockRatio !== null && stockRatio !== undefined && stockRatio > 100.01) {
        stockRatioTd.classList.add("is-ratio-over");
      }
      row.append(stockRatioTd);
      row.append(estimateEl("td", "num", formatPoints(usedPoints)));
      row.append(estimateEl("td", "num", formatShare(p.used_share)));
      row.append(estimateEl("td", "num", `${formatEstimateBox(p.standalone_demand_box)} 箱 / ${formatPoints(p.standalone_demand_units)} 条`));
      body.append(row);
    }
    table.append(body);
    const foot = document.createElement("tfoot");
    const footRow = document.createElement("tr");
    const sumTargetRatio = totalTargetCarton > 0 ? (totalDemandUnits / totalTargetCarton) * 100 : null;
    const sumStockRatio = totalStockCarton > 0 ? (totalDemandUnits / totalStockCarton) * 100 : null;
    footRow.append(estimateEl("td", "", "合计"));
    footRow.append(estimateEl("td", "num", `${formatEstimateBox(totalDemandBox)} 箱 / ${formatPoints(totalDemandUnits)} 条`));
    footRow.append(estimateEl("td", "num", `${formatEstimateBox(totalTargetBox)} 箱 / ${formatPoints(Math.round(totalTargetCarton))} 条`));
    footRow.append(estimateEl("td", "num", `${formatEstimateBox(totalStockBox)} 箱 / ${formatPoints(Math.round(totalStockCarton))} 条`));
    footRow.append(estimateEl("td", "num", sumTargetRatio === null ? "—" : formatShare(sumTargetRatio)));
    footRow.append(estimateEl("td", "num", sumStockRatio === null ? "—" : formatShare(sumStockRatio)));
    footRow.append(estimateEl("td", "num", formatPoints(totalUsedPoints)));
    footRow.append(estimateEl("td", "num", formatShare(totalUsedPoints > 0 ? 100 : 0)));
    footRow.append(estimateEl("td", "num", "—"));
    foot.append(footRow);
    table.append(foot);
    scroll.append(table); els.estimateTabContent.append(scroll);
  }

  function renderEstimateTiersTab() {
    els.estimateTabContent.replaceChildren();
    const tiers = estimateState.result?.tiers || [];
    if (!tiers.length) { els.estimateTabContent.append(estimateEl("div", "estimate-empty", "暂无积分段测算结果")); return; }
    const scroll = estimateEl("div", "estimate-table-scroll");
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headerRow = document.createElement("tr");
    const headers = [["积分段", false], ["客户数", true], ["总积分", true], ["户均", true], ["已用积分", true], ["剩余总积分", true], ["使用率", true], ["单户累计上限（政策）", true]];
    for (const [label, numeric] of headers) headerRow.append(makeEstimateTh(label, numeric));
    head.append(headerRow); table.append(head);
    const body = estimateEl("tbody");
    for (const tier of tiers) {
      const expanded = estimateState.expandedTiers.has(tier.seq);
      const row = document.createElement("tr");
      row.style.cursor = "pointer";
      row.addEventListener("click", () => {
        if (estimateState.expandedTiers.has(tier.seq)) estimateState.expandedTiers.delete(tier.seq);
        else estimateState.expandedTiers.add(tier.seq);
        renderEstimateTiersTab();
      });
      const last = tier.per_product?.length ? tier.per_product[tier.per_product.length - 1] : null;
      row.append(estimateEl("td", "", `${expanded ? "▾" : "▸"} ${tier.label}`));
      row.append(estimateEl("td", "num", formatPoints(tier.customer_count)));
      row.append(estimateEl("td", "num", formatPoints(tier.total_points)));
      row.append(estimateEl("td", "num", formatPoints(tier.avg_points)));
      row.append(estimateEl("td", "num", formatPoints(tier.total_used_points)));
      row.append(estimateEl("td", "num", formatPoints(tier.remaining_points)));
      row.append(estimateEl("td", "num", formatShare(tier.usage_rate)));
      row.append(estimateEl("td", "num", formatPoints(last?.policy_cumulative_points ?? 0)));
      body.append(row);
      if (expanded) {
        const detailRow = estimateEl("tr", "tier-detail-row");
        const td = document.createElement("td");
        td.colSpan = headers.length;
        const chain = estimateEl("div", "estimate-tier-chain");
        for (const entry of tier.per_product || []) chain.append(estimateEl("div", "estimate-chain-item", `${entry.name}：需求 ${formatPoints(entry.demand_units)} 条 · 使用 ${formatPoints(entry.used_points)} 分 · 单户上限 ${entry.cap} 条（${formatPoints(entry.policy_points)} 分，累计 ${formatPoints(entry.policy_cumulative_points)} 分）`));
        td.append(chain); detailRow.append(td); body.append(detailRow);
      }
    }
    table.append(body); scroll.append(table); els.estimateTabContent.append(scroll);
  }

  function renderEstimateWarningsTab() {
    els.estimateTabContent.replaceChildren();
    const warnings = estimateState.result?.warnings || [];
    if (!warnings.length) { els.estimateTabContent.append(estimateEl("div", "estimate-empty", "暂无异常与预警。")); return; }
    const scroll = estimateEl("div", "estimate-table-scroll");
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headRow = document.createElement("tr");
    for (const label of ["级别", "类型", "提示内容"]) headRow.append(estimateEl("th", label === "提示内容" ? "" : "num", label));
    head.append(headRow); table.append(head);
    const body = estimateEl("tbody");
    const levelLabels = { danger: "严重", warning: "警告", info: "提示" };
    for (const w of warnings) {
      const row = document.createElement("tr");
      row.append(estimateEl("td", "num", levelLabels[w.level] || w.level || "提示"));
      row.append(estimateEl("td", "num", w.type || ""));
      const td = document.createElement("td");
      appendEstimateTermText(td, w.message || "");
      row.append(td); body.append(row);
    }
    table.append(body); scroll.append(table); els.estimateTabContent.append(scroll);
  }

  function renderEstimateCustomersTab() {
    els.estimateTabContent.replaceChildren();
    const state = estimateState.customers;
    const toolbar = estimateEl("div", "estimate-customer-toolbar");
    const searchInput = document.createElement("input");
    searchInput.type = "search"; searchInput.placeholder = "搜索客户编码、名称、区县、档位"; searchInput.value = state.search;
    searchInput.addEventListener("input", () => {
      state.search = searchInput.value.trim(); state.page = 1;
      if (state.searchTimer) clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => loadEstimateCustomers(), 300);
    });
    toolbar.append(searchInput);
    const tierSelect = document.createElement("select");
    tierSelect.append(new Option("全部积分段", ""));
    for (const tier of estimateState.detail?.tiers || []) tierSelect.append(new Option(tier.label, String(tier.seq)));
    tierSelect.value = state.tierSeq;
    tierSelect.addEventListener("change", () => { state.tierSeq = tierSelect.value; state.page = 1; loadEstimateCustomers(); });
    toolbar.append(tierSelect);
    const districtSelect = document.createElement("select");
    districtSelect.id = "estimateCustomerDistrict";
    districtSelect.append(new Option("全部区县", ""));
    for (const d of state.data?.districts || []) districtSelect.append(new Option(d, d));
    districtSelect.value = state.district;
    districtSelect.addEventListener("change", () => { state.district = districtSelect.value; state.page = 1; loadEstimateCustomers(); });
    toolbar.append(districtSelect);
    const statusSelect = document.createElement("select");
    for (const [v, l] of [["all", "全部状态"], ["redeemed", "已兑换"], ["unredeemed", "未兑换"], ["remaining", "仍有剩余"], ["zero", "无剩余"]]) statusSelect.append(new Option(l, v));
    statusSelect.value = state.status;
    statusSelect.addEventListener("change", () => { state.status = statusSelect.value; state.page = 1; loadEstimateCustomers(); });
    toolbar.append(statusSelect);
    const sizeSelect = document.createElement("select");
    for (const size of [20, 50, 100, 200]) sizeSelect.append(new Option(`每页 ${size} 条`, String(size)));
    sizeSelect.value = String(state.pageSize);
    sizeSelect.addEventListener("change", () => { state.pageSize = Number(sizeSelect.value); state.page = 1; loadEstimateCustomers(); });
    toolbar.append(sizeSelect);
    const refreshBtn = estimateEl("button", "btn btn-ghost btn-small", "刷新");
    refreshBtn.type = "button"; refreshBtn.addEventListener("click", () => loadEstimateCustomers());
    toolbar.append(refreshBtn);
    els.estimateTabContent.append(toolbar);
    const container = estimateEl("div"); container.id = "estimateCustomerTableWrap";
    els.estimateTabContent.append(container);
    renderEstimateCustomerTable();
    if (!state.data && !state.loading) loadEstimateCustomers();
  }

  function updateEstimateCustomerDistrictOptions() {
    const select = document.getElementById("estimateCustomerDistrict");
    if (!select) return;
    const current = estimateState.customers.district || "";
    select.replaceChildren(new Option("全部区县", ""));
    for (const d of estimateState.customers.data?.districts || []) select.append(new Option(d, d));
    select.value = current;
  }

  async function loadEstimateCustomers() {
    const detail = estimateState.detail;
    if (!detail || estimateState.activeTab !== "customers") return;
    const state = estimateState.customers;
    const seq = ++state.seq;
    state.loading = true;
    renderEstimateCustomerTable();
    try {
      const data = await api(`/api/point-estimate/scenarios/${detail.id}/customers/query`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ search: state.search, tier_seq: state.tierSeq ? Number(state.tierSeq) : null, district: state.district || "", status: state.status, sort: state.sort, order: state.order, page: state.page, page_size: state.pageSize, config: estimateConfigPayload() }),
      });
      if (seq !== state.seq || estimateState.activeTab !== "customers") return;
      state.data = data; state.page = data.page || 1; state.loading = false;
      updateEstimateCustomerDistrictOptions(); renderEstimateCustomerTable();
    } catch (error) {
      if (seq === state.seq) { state.loading = false; toast(error.message, "error", 5200); renderEstimateCustomerTable(); }
    }
  }

  function renderEstimateCustomerTable() {
    const container = document.getElementById("estimateCustomerTableWrap");
    if (!container) return;
    container.replaceChildren();
    const state = estimateState.customers;
    const data = state.data;
    if (!data) { container.append(estimateEl("div", "estimate-empty", state.loading ? "正在加载客户明细…" : "暂无客户明细")); return; }
    const scroll = estimateEl("div", "estimate-table-scroll");
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headerRow = document.createElement("tr");
    const headers = [["客户编码", false], ["客户名称", false], ["区县", false], ["档位", false], ["积分段", false], ["当前积分", true], ["合计使用", true], ["最终剩余", true], ["使用率", true], ["操作", true]];
    for (const [label, numeric] of headers) headerRow.append(estimateEl("th", numeric ? "num" : "", label));
    head.append(headerRow); table.append(head);
    const body = estimateEl("tbody");
    if (!data.items?.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 10; td.style.textAlign = "center"; td.style.color = "var(--muted)"; td.textContent = "没有符合筛选条件的客户";
      tr.append(td); body.append(tr);
    }
    for (const row of data.items || []) {
      const tr = document.createElement("tr");
      tr.append(estimateEl("td", "", row.customer_code));
      tr.append(estimateEl("td", "", row.customer_name || "—"));
      tr.append(estimateEl("td", "", row.district || "—"));
      tr.append(estimateEl("td", "", row.tier_text || "—"));
      tr.append(estimateEl("td", "", row.tier_label || "—"));
      tr.append(estimateEl("td", "num", formatPoints(row.available_points)));
      tr.append(estimateEl("td", "num", formatPoints(row.total_used)));
      tr.append(estimateEl("td", "num", formatPoints(row.final_remaining)));
      tr.append(estimateEl("td", "num", formatShare(row.usage_rate)));
      const actionTd = document.createElement("td"); actionTd.className = "num";
      const btn = estimateEl("button", "btn btn-ghost btn-small", "查看"); btn.type = "button";
      btn.addEventListener("click", () => openEstimateCustomerDrawer(row));
      actionTd.append(btn); tr.append(actionTd); body.append(tr);
    }
    table.append(body); scroll.append(table); container.append(scroll);
    const pagination = estimateEl("div", "estimate-pagination");
    pagination.append(estimateEl("span", "", `共 ${formatPoints(data.total)} 户 · 第 ${data.page} / ${data.total_pages} 页`));
    const actions = estimateEl("div", "pager-actions");
    const prev = estimateEl("button", "btn btn-ghost btn-small", "上一页"); prev.type = "button"; prev.disabled = data.page <= 1 || state.loading;
    prev.addEventListener("click", () => { if (state.page > 1) { state.page -= 1; loadEstimateCustomers(); } });
    const next = estimateEl("button", "btn btn-ghost btn-small", "下一页"); next.type = "button"; next.disabled = data.page >= data.total_pages || state.loading;
    next.addEventListener("click", () => { if (state.page < data.total_pages) { state.page += 1; loadEstimateCustomers(); } });
    actions.append(prev, next); pagination.append(actions); container.append(pagination);
  }

  function openEstimateCustomerDrawer(row) {
    els.drawerTitle.textContent = row.customer_name || row.customer_code;
    els.drawerSubtitle.textContent = `编码 ${row.customer_code} · ${row.district || "—"} · ${row.tier_text || "—"}`;
    els.drawerBody.replaceChildren();
    const grid = estimateEl("div", "detail-grid");
    grid.append(detailItem("当前可用积分", formatPoints(row.available_points)));
    grid.append(detailItem("积分段", row.tier_label));
    grid.append(detailItem("合计使用积分", formatPoints(row.total_used)));
    grid.append(detailItem("最终剩余积分", formatPoints(row.final_remaining)));
    grid.append(detailItem("积分使用率", formatShare(row.usage_rate)));
    grid.append(detailItem("兑换商品数", `${(row.steps || []).filter((s) => s.actual > 0).length} / ${row.steps?.length || 0}`));
    els.drawerBody.append(grid);
    const wrap = estimateEl("div", "estimate-table-scroll estimate-customer-table");
    wrap.style.maxHeight = "none";
    const table = estimateEl("table", "estimate-table");
    const head = estimateEl("thead");
    const headRow = document.createElement("tr");
    for (const [label, numeric] of [["序号", true], ["商品名称", false], ["分值", true], ["理论量", true], ["设置上限", true], ["实际量", true], ["使用积分", true], ["剩余积分", true]]) headRow.append(estimateEl("th", numeric ? "num" : "", label));
    head.append(headRow); table.append(head);
    const body = estimateEl("tbody");
    (row.steps || []).forEach((step, index) => {
      const tr = document.createElement("tr");
      tr.append(estimateEl("td", "num", String(index + 1)));
      tr.append(estimateEl("td", "", step.name));
      tr.append(estimateEl("td", "num", formatPoints(step.points)));
      tr.append(estimateEl("td", "num", formatPoints(step.theoretical)));
      tr.append(estimateEl("td", "num", formatPoints(step.cap)));
      tr.append(estimateEl("td", "num", formatPoints(step.actual)));
      tr.append(estimateEl("td", "num", formatPoints(step.used)));
      tr.append(estimateEl("td", "num", formatPoints(step.remaining)));
      body.append(tr);
    });
    table.append(body); wrap.append(table); els.drawerBody.append(wrap);
    els.drawerOverlay.classList.remove("hidden");
  }

  async function activateEstimateModule() {
    if (state.module === "estimate" && state.initialized) return;
    pushNavHistory({ key: "estimate", module: "estimate" });
    state.module = "estimate"; state.initialized = true; viewSeq += 1;
    closeDrawer(); closeConfirm(); closeDateModal(); closeMonthModal(); closeEstimatePresetModal(); closeEstimateExportModal(); closeClassStatusModal(); hideEstimateTermBubble();
    estimateState.detail = null; estimateState.result = null; estimateState.dirty = false;
    estimateState.undoStack = []; estimateState.activeTab = "products";
    estimateState.selectedPreset = "custom";
    estimateState.customers.data = null;
    els.versionTitle.textContent = "积分测算";
    els.versionMeta.textContent = "按激励商品优先级与积分段上限测算客户积分兑换与货源消耗";
    updateModuleUI();
    await loadEstimateContext();
    renderNavTrail();
  }

  function bindEstimateEvents() {
    if (!els.estimateView) return;
    loadEstimateCollapsedPanels();
    applyEstimateCollapsedPanels();
    els.estimateCycleSelect?.addEventListener("change", () => {
      const nextId = Number(els.estimateCycleSelect.value);
      if (!nextId || nextId === estimateState.cycleId) return;
      if (estimateGuardDirty(async () => loadEstimateContext(nextId))) {
        if (estimateState.cycleId) els.estimateCycleSelect.value = String(estimateState.cycleId);
        return;
      }
      loadEstimateContext(nextId);
    });
    els.estimateScenarioSelect?.addEventListener("change", () => {
      const nextId = Number(els.estimateScenarioSelect.value);
      if (!nextId || Number(estimateState.detail?.id) === nextId) return;
      if (estimateGuardDirty(async () => loadEstimateScenario(nextId))) {
        if (estimateState.detail) els.estimateScenarioSelect.value = String(estimateState.detail.id);
        return;
      }
      loadEstimateScenario(nextId);
    });
    els.estimateNew?.addEventListener("click", () => runEstimateWithDirtyGuard(() => createEstimateScenario()));
    els.estimateDuplicate?.addEventListener("click", () => runEstimateWithDirtyGuard(() => duplicateEstimateScenario()));
    els.estimateSave?.addEventListener("click", () => saveEstimate());
    els.estimateConfirm?.addEventListener("click", confirmEstimateScenario);
    els.estimateRefreshSource?.addEventListener("click", () => runEstimateWithDirtyGuard(() => refreshEstimateSource()));
    els.estimateSyncPriority?.addEventListener("click", syncEstimatePriority);
    els.estimateDelete?.addEventListener("click", deleteEstimateScenario);
    els.estimateExport?.addEventListener("click", exportEstimateScenario);
    els.estimateExportCancel?.addEventListener("click", closeEstimateExportModal);
    els.estimateExportConfirm?.addEventListener("click", confirmEstimateExport);
    els.estimateExportOverlay?.addEventListener("click", (e) => { if (e.target === els.estimateExportOverlay) closeEstimateExportModal(); });
    document.querySelectorAll("input[name='estimateExportMode']").forEach((radio) => {
      radio.addEventListener("change", syncEstimateExportModeUI);
    });
    document.querySelectorAll("input[name='pointsExportMode']").forEach((radio) => {
      radio.addEventListener("change", syncPointsExportModeUI);
    });
    els.pointsExportCancel?.addEventListener("click", closePointsExportModal);
    els.pointsExportConfirm?.addEventListener("click", confirmPointsExport);
    els.pointsExportOverlay?.addEventListener("click", (e) => { if (e.target === els.pointsExportOverlay) closePointsExportModal(); });
    els.importInnerCodesBtn?.addEventListener("click", () => {
      if (!els.importInnerCodesInput) return;
      els.importInnerCodesInput.value = "";
      els.importInnerCodesInput.click();
    });
    els.importInnerCodesInput?.addEventListener("change", async (event) => {
      const file = event.target?.files?.[0];
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      if (state.activeVersionId) {
        form.append("version_id", String(state.activeVersionId));
      }
      setLoading(true);
      try {
        const res = await fetch("/api/products/import-inner-codes", {
          method: "POST",
          body: form,
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || `导入失败（${res.status}）`);
        }
        toast(
          `内码导入成功：更新映射 ${data.mapping_updated} 条，回填商品 ${data.products_backfilled} 条，消警 ${data.anomalies_cleared} 条`,
          "success",
          4200
        );
        await refreshAfterReview();
      } catch (err) {
        toast(err.message, "error", 6000);
      } finally {
        setLoading(false);
      }
    });
    els.estimateExportList?.addEventListener("change", syncEstimateExportAllCheckbox);
    els.estimateExportAll?.addEventListener("change", () => {
      const checked = Boolean(els.estimateExportAll.checked);
      for (const box of els.estimateExportList?.querySelectorAll("input[data-export-sheet]") || []) {
        box.checked = checked;
      }
      syncEstimateExportAllCheckbox();
    });
    els.estimateUndo?.addEventListener("click", undoEstimate);
    els.estimateClearCaps?.addEventListener("click", clearEstimateCaps);
    els.estimateClearColumns?.addEventListener("click", openEstimateColumnPicker);
    els.estimateColumnsCancel?.addEventListener("click", closeEstimateColumnPicker);
    els.estimateColumnsConfirm?.addEventListener("click", confirmEstimateColumnPicker);
    els.estimateColumnsOverlay?.addEventListener("click", (e) => { if (e.target === els.estimateColumnsOverlay) closeEstimateColumnPicker(); });
    els.estimateColumnsList?.addEventListener("change", syncEstimateColumnAllCheckbox);
    els.estimateColumnsAll?.addEventListener("change", () => {
      const checked = Boolean(els.estimateColumnsAll.checked);
      for (const box of els.estimateColumnsList?.querySelectorAll("input[data-column-checkbox]") || []) {
        box.checked = checked;
      }
    });
    for (const toggle of els.estimatePanelToggles || []) {
      toggle.addEventListener("click", () => toggleEstimatePanel(toggle.dataset.estimateCollapse));
    }
    els.estimatePresetPreview?.addEventListener("click", () => runEstimatePreset(estimateState.selectedPreset));
    els.estimateNameInput?.addEventListener("input", () => {
      if (!estimateState.detail || estimateReadOnly()) return;
      if (els.estimateNameInput.value !== estimateState.detail.name) { estimateState.detail.name = els.estimateNameInput.value; markEstimateDirty(); }
    });
    for (const button of els.estimateTabs || []) {
      button.addEventListener("click", () => {
        estimateState.activeTab = button.dataset.estimateTab;
        if (estimateState.collapsedPanels?.tabs) {
          toggleEstimatePanel("tabs", false);
        }
        renderEstimateTab();
      });
    }
    els.estimatePresetCancel?.addEventListener("click", closeEstimatePresetModal);
    els.estimatePresetApply?.addEventListener("click", applyEstimatePreset);
    els.estimatePresetOverlay?.addEventListener("click", (e) => { if (e.target === els.estimatePresetOverlay) closeEstimatePresetModal(); });
    window.addEventListener("scroll", hideEstimateTermBubble, true);
    window.addEventListener("resize", hideEstimateTermBubble);
  }

  // ---------- events ----------

  function bindEvents() {
    bindEstimateEvents();
    els.classStatusCancel?.addEventListener("click", closeClassStatusModal);
    els.classStatusConfirm?.addEventListener("click", confirmClassStatusModal);
    els.classStatusOverlay?.addEventListener("click", (e) => {
      if (e.target === els.classStatusOverlay) closeClassStatusModal();
    });
    els.sidebarToggle?.addEventListener("click", toggleSidebar);
    els.navBack?.addEventListener("click", navigateBack);
    for (const button of els.moduleButtons) {
      button.addEventListener("click", () => {
        if (uploading || settingsState.saving) {
          return;
        }
        const target = button.dataset.module;
        if (state.module === "points" && target === "points") {
          return;
        }
        if (state.module === "estimate" && target === "estimate") {
          return;
        }
        if (settingsState.active && settingsHasUnsavedChanges()) {
          openConfirm({
            title: "放弃未保存的修改？",
            text:
              "当前积分区间方案有未保存的修改，切换模块后将丢失这些修改。",
            confirmLabel: "放弃修改",
            danger: true,
            action: () => {
              exitSettings();
              activateModule(target);
            },
          });
          return;
        }
        if (pointsHasUnsavedChanges()) {
          openConfirm({
            title: "放弃未保存的修改？",
            text:
              "当前商品积分有未保存的修改，切换模块后将丢失这些修改。",
            confirmLabel: "放弃修改",
            danger: true,
            action: () => activateModule(target),
          });
          return;
        }
        if (estimateHasUnsavedChanges()) {
          openConfirm({
            title: "放弃未保存的修改？",
            text: "当前积分测算方案有未保存的修改，切换模块后将丢失这些修改。",
            confirmLabel: "放弃修改", danger: true,
            action: () => activateModule(target),
          });
          return;
        }
        activateModule(target);
      });
    }

    els.settingsButton.addEventListener("click", () => {
      if (uploading || settingsState.saving) {
        return;
      }
      if (estimateHasUnsavedChanges()) {
        estimateGuardDirty(() => enterSettings());
        return;
      }
      enterSettings();
    });

    els.uploadTrigger.addEventListener("click", () => {
      if (state.module === "center") {
        els.centerPipeline.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
      openUploadWizard(state.module);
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
      const file = event.dataTransfer?.files?.[0];
      if (state.module === "center") {
        return;
      }
      openUploadWizard(state.module, file);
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
    els.addRecordBtn.addEventListener("click", openAddRecordModal);
    els.recordCancel.addEventListener("click", closeRecordModal);
    els.recordConfirm.addEventListener("click", confirmAddRecord);
    els.recordOverlay.addEventListener("click", (event) => {
      if (event.target === els.recordOverlay) {
        closeRecordModal();
      }
    });
    for (const button of els.inventoryUnitButtons) {
      button.addEventListener("click", () => {
        setInventoryUnit(button.dataset.inventoryUnit);
      });
    }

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
      if (state.module === "points") {
        if (pointsState.tab === "incentive") {
          const url = incentiveExportUrl();
          if (!url) {
            return;
          }
          window.location.href = url;
          toast("正在生成 Excel 文件…", "success", 2600);
          return;
        }
        openPointsExportModal();
        return;
      }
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
    els.confirmDelete.addEventListener("click", handleConfirm);

    els.dateCancel.addEventListener("click", closeDateModal);
    els.dateOverlay.addEventListener("click", (event) => {
      if (event.target === els.dateOverlay) {
        closeDateModal();
      }
    });
    els.dateConfirm.addEventListener("click", confirmDateUpload);

    els.monthCancel.addEventListener("click", closeMonthModal);
    els.monthOverlay.addEventListener("click", (event) => {
      if (event.target === els.monthOverlay) {
        closeMonthModal();
      }
    });
    els.monthConfirm.addEventListener("click", confirmMonthUpload);

    els.centerMonthSelect.addEventListener("change", () => {
      loadCenter(Number(els.centerMonthSelect.value) || null, null);
    });
    els.centerWeekSelect.addEventListener("change", () => {
      loadCenter(
        Number(els.centerMonthSelect.value) || null,
        Number(els.centerWeekSelect.value) || null
      );
    });

    for (const button of els.settingsNavItems) {
      button.addEventListener("click", () =>
        switchSettingsSection(button.dataset.settingsSection)
      );
    }
    els.calendarPrev.addEventListener("click", () => {
      calendarState.month -= 1;
      if (calendarState.month < 1) {
        calendarState.month = 12;
        calendarState.year -= 1;
      }
      calendarState.selectedId = null;
      loadCalendar();
    });
    els.calendarNext.addEventListener("click", () => {
      calendarState.month += 1;
      if (calendarState.month > 12) {
        calendarState.month = 1;
        calendarState.year += 1;
      }
      calendarState.selectedId = null;
      loadCalendar();
    });
    els.calendarToday.addEventListener("click", () => {
      const now = new Date();
      calendarState.year = now.getFullYear();
      calendarState.month = now.getMonth() + 1;
      calendarState.selectedId = null;
      loadCalendar();
    });
    els.calendarNewMonth.addEventListener("click", () =>
      openCycleModal("month")
    );
    els.calendarNewWeek.addEventListener("click", () =>
      openCycleModal("week")
    );

    els.batchSelectAll.addEventListener("click", selectAllFiltered);
    els.batchClearReview.addEventListener("click", () =>
      runBatchReview("clear")
    );
    els.batchRestoreReview.addEventListener("click", () =>
      runBatchReview("restore")
    );
    els.batchExport.addEventListener("click", exportSelected);
    els.batchDelete.addEventListener("click", askBatchDelete);
    els.batchClear.addEventListener("click", () => {
      state.selection.clear();
      renderTable(state.pageItems || []);
      renderBatchBar();
    });

    els.pageSizeSelect.addEventListener("change", () => {
      const size = Number(els.pageSizeSelect.value) || PAGE_SIZE;
      state.pageSize = size;
      state.page = 1;
      refreshRecordsOnly();
    });
    els.pageJumpGo.addEventListener("click", () =>
      goToPage(els.pageJumpInput.value)
    );
    els.pageJumpInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        goToPage(els.pageJumpInput.value);
      }
    });

    els.filterPopoverClose.addEventListener("click", closeFilterPopover);
    els.filterPopoverApply.addEventListener("click", applyFilterPopover);
    els.filterPopoverClear.addEventListener("click", () => {
      filterState.temp.clear();
      renderFilterPopoverOptions();
    });
    els.filterPopoverSearch.addEventListener("input", () => {
      if (filterState.context !== "table") {
        renderFilterPopoverOptions();
        return;
      }
      clearTimeout(filterSearchTimer);
      filterSearchTimer = setTimeout(refreshFilterOptions, 180);
    });
    document.addEventListener("click", (event) => {
      if (
        filterState.open &&
        !els.filterPopover.contains(event.target) &&
        !event.target.closest(".th-label-btn")
      ) {
        closeFilterPopover();
      }
    });

    els.cycleCancel.addEventListener("click", closeCycleModal);
    els.cycleDelete.addEventListener("click", deleteEditingCycle);
    els.cycleOverlay.addEventListener("click", (event) => {
      if (event.target === els.cycleOverlay) {
        closeCycleModal();
      }
    });
    els.cycleConfirm.addEventListener("click", confirmCycle);
    els.cycleMonth.addEventListener("change", () => {
      if (!els.cycleMonth.value) {
        return;
      }
      const start = `${els.cycleMonth.value}-01`;
      els.cycleStart.value = start;
      els.cycleEnd.value = monthEnd(start);
    });
    els.cycleStart.addEventListener("change", () => {
      if (!els.cycleStart.value) {
        return;
      }
      if (els.cycleLevel.value === "month") {
        els.cycleEnd.value = monthEnd(els.cycleStart.value);
      } else {
        els.cycleEnd.value = addDays(els.cycleStart.value, 6);
      }
    });

    els.wizardCancel.addEventListener("click", closeUploadWizard);
    els.wizardOverlay.addEventListener("click", (event) => {
      if (event.target === els.wizardOverlay) {
        closeUploadWizard();
      }
    });
    els.wizardConfirm.addEventListener("click", submitWizardUpload);
    els.wizardFile.addEventListener("change", () => {
      const file = els.wizardFile.files?.[0] || null;
      wizardState.file = file;
      els.wizardFileName.textContent = file ? file.name : "点击选择文件";
      updateWizardConfirm();
    });
    els.wizardMonth.addEventListener("change", () => {
      fillWizardWeeks();
      renderWizardExtra();
      refreshWizardDeps();
    });
    els.wizardWeek.addEventListener("change", () => {
      renderWizardExtra();
      refreshWizardDeps();
    });

    els.pointRangeSave.addEventListener("click", askSavePointRanges);
    els.pointRangeReset.addEventListener("click", resetPointRanges);
    els.pointRangeAdd.addEventListener("click", addPointRange);
    if (els.pointRangeStartCycle) {
      els.pointRangeStartCycle.addEventListener("change", () => {
        settingsState.startCycleId = els.pointRangeStartCycle.value;
        renderPointRangeStartHint();
        updatePointRangeState();
      });
    }
    if (els.pointRangeDialogCycle) {
      els.pointRangeDialogCycle.addEventListener(
        "change",
        renderPointRangeDialogHint
      );
    }
    if (els.pointRangeDialogCancel) {
      els.pointRangeDialogCancel.addEventListener(
        "click",
        closePointRangeDialog
      );
    }
    if (els.pointRangeOverlay) {
      els.pointRangeOverlay.addEventListener("click", (event) => {
        if (event.target === els.pointRangeOverlay) {
          closePointRangeDialog();
        }
      });
    }
    if (els.pointRangeDialogConfirm) {
      els.pointRangeDialogConfirm.addEventListener(
        "click",
        confirmPointRangeDialog
      );
    }
    els.pointRangeNewValue.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addPointRange();
      }
    });

    els.formulaNew.addEventListener("click", () => createFormulaScheme());
    els.formulaDuplicate.addEventListener("click", duplicateFormulaScheme);
    els.formulaActivate.addEventListener("click", askActivateFormulaScheme);
    els.formulaDelete.addEventListener("click", askDeleteFormulaScheme);
    els.formulaSave.addEventListener("click", saveFormulaScheme);
    els.formulaName.addEventListener("input", () => {
      if (!formulaState.draft) {
        return;
      }
      formulaState.draft.name = els.formulaName.value;
      updateFormulaState();
    });
    els.formulaMarginRate.addEventListener("input", () => {
      if (!formulaState.draft) {
        return;
      }
      formulaState.draft.margin_rate =
        Number(els.formulaMarginRate.value || 0) / 100;
      updateFormulaState();
    });
    els.formulaConsumptionRate.addEventListener("input", () => {
      if (!formulaState.draft) {
        return;
      }
      formulaState.draft.consumption_rate =
        Number(els.formulaConsumptionRate.value || 0) / 100;
      updateFormulaState();
    });

    els.pointsShowAll.addEventListener("change", () => {
      pointsState.showAll = els.pointsShowAll.checked;
      pointsState.page = 1;
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });

    els.incentiveShowAll.addEventListener("change", () => {
      incentiveState.showAll = els.incentiveShowAll.checked;
      incentiveState.page = 1;
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });

    els.pointsAutoTop.addEventListener("change", () => {
      pointsState.autoTop = els.pointsAutoTop.checked;
      pointsState.page = 1;
      computePointsFiltered();
      renderPointsTable();
    });

    els.incentiveAutoTop.addEventListener("change", () => {
      incentiveState.autoTop = els.incentiveAutoTop.checked;
      incentiveState.page = 1;
      computeIncentiveFiltered();
      renderIncentiveTable();
    });

    els.pointsPrevPlan.addEventListener("click", () => {
      askApplyPreviousPlan("points");
    });

    els.incentivePrevPlan.addEventListener("click", () => {
      askApplyPreviousPlan("incentive");
    });

    els.incentiveCycleSelect.addEventListener("change", () => {
      incentiveState.cycleId =
        Number(els.incentiveCycleSelect.value) || null;
    });

    els.pointsSearch.addEventListener("input", () => {
      if (pointsSearchTimer) {
        clearTimeout(pointsSearchTimer);
      }
      pointsSearchTimer = setTimeout(() => {
        pointsState.filters.search = els.pointsSearch.value.trim();
        pointsFiltersChanged();
      }, 260);
    });

    els.pointsCycleSelect.addEventListener("change", () => {
      const week = pointsState.weekCycles.find(
        (item) => String(item.id) === els.pointsCycleSelect.value
      );
      if (!week) {
        return;
      }
      if (pointsState.dirty) {
        const previous = pointsState.cycleId;
        els.pointsCycleSelect.value = previous ? String(previous) : "";
        openConfirm({
          title: "切换保存周期？",
          text: "当前本期积分有未保存的修改，切换周期将丢失这些修改。",
          confirmLabel: "切换周期",
          danger: true,
          action: () => switchPointsCycle(week),
        });
        return;
      }
      switchPointsCycle(week);
    });

    els.pointsResetFilters.addEventListener("click", () => {
      pointsState.filters = defaultColumnFilters(pointsFilterDefs());
      pointsState.sort = { field: "manual", order: "asc" };
      pointsState.showAll = false;
      els.pointsShowAll.checked = false;
      pointsState.selection.clear();
      pointsState.page = 1;
      renderPointsFilters();
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });

    els.pointsSelectAll.addEventListener("click", () => {
      for (const entry of pointsState.filtered) {
        pointsState.selection.add(entry.item_id);
      }
      renderPointsTable();
      updatePointsControls();
    });
    els.pointsPageSize.addEventListener("change", () => {
      pointsState.pageSize = Number(els.pointsPageSize.value) || PAGE_SIZE;
      pointsState.page = 1;
      renderPointsTable();
    });
    els.pointsPageJumpGo.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(pointsState.filtered.length / pointsState.pageSize)
      );
      pointsState.page = Math.min(
        Math.max(1, Number(els.pointsPageJump.value) || 1),
        totalPages
      );
      renderPointsTable();
    });
    els.pointsPageJump.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        els.pointsPageJumpGo.click();
      }
    });

    els.pointsPrevPage.addEventListener("click", () => {
      if (pointsState.page > 1) {
        pointsState.page -= 1;
        renderPointsTable();
      }
    });

    els.pointsNextPage.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(
          pointsState.filtered.length / pointsState.pageSize
        )
      );
      if (pointsState.page < totalPages) {
        pointsState.page += 1;
        renderPointsTable();
      }
    });

    els.pointsSave.addEventListener("click", askSavePoints);
    els.pointsBatchEnable.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_enabled = true;
      }, "已批量启用所选商品");
    });
    els.pointsBatchDisable.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_enabled = false;
      }, "已批量停用所选商品");
    });
    els.pointsBatchManual.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_manual = true;
        entry.estimated_points = entry.loss_based_points;
        entry.current_points = entry.estimated_points;
      }, "已批量改为人工赋分");
    });
    els.pointsBatchClass.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_manual = false;
        entry.estimated_points = entry.class_points;
        entry.current_points = entry.estimated_points;
      }, "已批量改为价类赋分");
    });
    els.pointsBatchClear.addEventListener("click", () => {
      pointsState.selection.clear();
      renderPointsTable();
      updatePointsControls();
    });
    els.pointsBackToDraft.addEventListener("click", () => {
      selectPointsVersion(pointsState.activeVersionId, {
        force: true,
      });
    });

    els.pointsTabNurture.addEventListener("click", () => {
      switchPointsTab("nurture");
    });
    els.pointsTabIncentive.addEventListener("click", () => {
      switchPointsTab("incentive");
    });

    els.incentiveSearch.addEventListener("input", () => {
      if (incentiveSearchTimer) {
        clearTimeout(incentiveSearchTimer);
      }
      incentiveSearchTimer = setTimeout(() => {
        incentiveState.filters.search =
          els.incentiveSearch.value.trim();
        incentiveFiltersChanged();
      }, 260);
    });

    els.incentiveResetFilters.addEventListener("click", () => {
      incentiveState.filters = defaultColumnFilters(incentiveFilterDefs());
      incentiveState.sort = { field: "manual", order: "asc" };
      incentiveState.showAll = false;
      els.incentiveShowAll.checked = false;
      incentiveState.selection.clear();
      incentiveState.page = 1;
      renderIncentiveFilters();
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });

    els.incentiveSelectAll.addEventListener("click", () => {
      for (const entry of incentiveState.filtered) {
        incentiveState.selection.add(entry.item_id);
      }
      renderIncentiveTable();
      updateIncentiveControls();
    });
    els.incentivePageSize.addEventListener("change", () => {
      incentiveState.pageSize =
        Number(els.incentivePageSize.value) || PAGE_SIZE;
      incentiveState.page = 1;
      renderIncentiveTable();
    });
    els.incentivePageJumpGo.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(incentiveState.filtered.length / incentiveState.pageSize)
      );
      incentiveState.page = Math.min(
        Math.max(1, Number(els.incentivePageJump.value) || 1),
        totalPages
      );
      renderIncentiveTable();
    });
    els.incentivePageJump.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        els.incentivePageJumpGo.click();
      }
    });

    els.incentivePrevPage.addEventListener("click", () => {
      if (incentiveState.page > 1) {
        incentiveState.page -= 1;
        renderIncentiveTable();
      }
    });

    els.incentiveNextPage.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(
          incentiveState.filtered.length / incentiveState.pageSize
        )
      );
      if (incentiveState.page < totalPages) {
        incentiveState.page += 1;
        renderIncentiveTable();
      }
    });

    els.incentiveSave.addEventListener("click", askSaveIncentive);
    els.incentiveRetry.addEventListener("click", retryIncentive);
    els.incentiveBatchEnable.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_enabled = true;
      }, "已批量启用所选激励商品");
    });
    els.incentiveBatchDisable.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_enabled = false;
      }, "已批量停用所选激励商品");
    });
    els.incentiveBatchManual.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_manual = true;
        entry.current_points = entry.estimated_points;
      }, "已批量允许人工赋分");
    });
    els.incentiveBatchLock.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_manual = false;
        entry.current_points = entry.estimated_points;
      }, "已批量锁定为测算积分");
    });
    els.incentiveBatchClear.addEventListener("click", () => {
      incentiveState.selection.clear();
      renderIncentiveTable();
      updateIncentiveControls();
    });
    els.incentiveBackToCurrent.addEventListener("click", () => {
      loadIncentiveVersionData(pointsState.activeVersionId);
    });

    window.addEventListener("beforeunload", (event) => {
      if (
        settingsHasUnsavedChanges() ||
        pointsHasUnsavedChanges() ||
        estimateHasUnsavedChanges()
      ) {
        event.preventDefault();
        event.returnValue = "";
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") {
        return;
      }
      hideEstimateTermBubble();
      if (!els.monthOverlay.classList.contains("hidden")) {
        closeMonthModal();
      } else if (!els.dateOverlay.classList.contains("hidden")) {
        closeDateModal();
      } else if (filterState.open) {
        closeFilterPopover();
      } else if (
        els.classStatusOverlay &&
        !els.classStatusOverlay.classList.contains("hidden")
      ) {
        closeClassStatusModal();
      } else if (
        els.estimateExportOverlay &&
        !els.estimateExportOverlay.classList.contains("hidden")
      ) {
        closeEstimateExportModal();
      } else if (
        els.estimateColumnsOverlay &&
        !els.estimateColumnsOverlay.classList.contains("hidden")
      ) {
        closeEstimateColumnPicker();
      } else if (
        els.estimatePresetOverlay &&
        !els.estimatePresetOverlay.classList.contains("hidden")
      ) {
        closeEstimatePresetModal();
      } else if (
        els.pointRangeOverlay &&
        !els.pointRangeOverlay.classList.contains("hidden")
      ) {
        closePointRangeDialog();
      } else if (!els.confirmOverlay.classList.contains("hidden")) {
        closeConfirm();
      } else if (!els.drawerOverlay.classList.contains("hidden")) {
        closeDrawer();
      }
    });
  }

  async function init() {
    state.filters = defaultFilters();
    initSidebar();
    bindEvents();
    await activateCenter();
    navState.ready = true;
    renderNavTrail();
  }

  init();
})();
