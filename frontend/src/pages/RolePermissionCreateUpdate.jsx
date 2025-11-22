import { useState, useEffect } from "react";
import { Autocomplete, TextField, Box, Button } from "@mui/material";
import { getAllPermissions, getAllRoles } from "../api/users/apiUser";
import { useForm, Controller } from "react-hook-form";
import { yupResolver } from "@hookform/resolvers/yup";
import * as yup from "yup";

// Schema expects role_id and permission_id
const schema = yup.object().shape({
  role_id: yup.string().required("Role is required"),
  permission_id: yup.string().required("Permission is required"),
});

function RolePermissionCreateUpdate({ onCancel, onSubmit, defaultData = {} }) {
  const {
    handleSubmit,
    control,
    reset,
    formState: { errors },
  } = useForm({
    defaultValues: {
      role_id: "",
      permission_id: "",
    },
    resolver: yupResolver(schema),
  });

  const [allPermissions, setAllPermissions] = useState([]);
  const [allRoles, setAllRoles] = useState([]);
  
  useEffect(() => {
    const fetchData = async () => {
      try {
        const [permissionsRes, rolesRes] = await Promise.all([
          getAllPermissions(),
          getAllRoles(),
        ]);
        setAllPermissions(permissionsRes.data.result || []);
        setAllRoles(rolesRes.data.result || []);
      } catch (error) {
        console.error("Error fetching roles or permissions:", error);
      }
    };

    fetchData();

    if (defaultData) {
      reset(defaultData);
    }
  }, [defaultData, reset]);

  const onFormSubmit = (data) => {
    onSubmit({ ...defaultData, ...data });
  };

  return (
    <Box
      component="form"
      onSubmit={handleSubmit(onFormSubmit)}
      sx={{ p: 2, width: "100%", display: "flex", flexDirection: "column", gap: 2 }}
    >
      {/* Role Autocomplete */}
      <Controller
        name="role_id"
        control={control}
        render={({ field }) => (
          <Autocomplete
            options={allRoles}
            getOptionLabel={(option) => option?.name || ""}
            value={allRoles.find((r) => r.id === field.value) || null}
            onChange={(_, newValue) => {
              field.onChange(newValue ? newValue.id : "");
            }}
            renderInput={(params) => (
              <TextField
                {...params}
                label="Select Role"
                error={!!errors.role_id}
                helperText={errors.role_id?.message}
              />
            )}
          />
        )}
      />

      {/* Permission Autocomplete */}
     <Controller
        name="permission_id"
        control={control}
        render={({ field }) => (
            <Autocomplete
            options={allPermissions}
            getOptionLabel={(option) =>
                option?.permission ? option.permission : ""
            }
            value={allPermissions.find((p) => p.id === field.value) || null}
            onChange={(_, newValue) => {
                field.onChange(newValue ? newValue.id : "");
            }}
            renderInput={(params) => (
                <TextField
                {...params}
                label="Select Permission"
                error={!!errors.permission_id}
                helperText={errors.permission_id?.message}
                />
            )}
            />
        )}
        />
        <Box gap={2} mt={2} sx={{ display: 'flex' }}>
            <Button type="submit" variant="contained">
            {defaultData ? 'Update Permission' : 'Create Permission'}
            </Button>
            <Button onClick={onCancel} variant="outlined">
            Cancel
            </Button>
        </Box>
    </Box>
  );
}

export default RolePermissionCreateUpdate;
