"""
AWS CDK Stack for FotoShr Photo Sharing Application
Implements secure infrastructure with IAM roles and best practices
"""

import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_iam as iam,
    aws_ec2 as ec2,
    aws_ecs as ecs,
    aws_rds as rds,
    aws_s3 as s3,
    aws_logs as logs,
    aws_elasticloadbalancingv2 as elbv2,
    aws_certificatemanager as acm,
    aws_route53 as route53,
    aws_secretsmanager as secretsmanager,
    RemovalPolicy,
    Duration
)
from constructs import Construct

class FotoShrStack(Stack):
    
    def __init__(self, scope: Construct, construct_id: str, environment: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        
        self.env_name = environment
        
        # Create VPC and networking
        self.create_vpc()
        
        # Create S3 bucket for image storage
        self.create_s3_bucket()
        
        # Create RDS PostgreSQL database
        self.create_rds_database()
        
        # Create IAM roles with security best practices
        self.create_iam_roles()
        
        # Create ECS cluster and service
        self.create_ecs_cluster()
        
        # Create Application Load Balancer
        self.create_load_balancer()
        
        # Create ECS Fargate service and task definition
        self.create_fargate_service()
        
    def create_vpc(self):
        """Create VPC with public and private subnets"""
        self.vpc = ec2.Vpc(
            self, "FotoShrVPC",
            max_azs=2,
            nat_gateways=1,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Database",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                )
            ]
        )
        
        # Add VPC flow logs for security monitoring
        self.vpc_flow_logs = ec2.FlowLog(
            self, "VPCFlowLogs",
            resource_type=ec2.FlowLogResourceType.from_vpc(self.vpc),
            destination=ec2.FlowLogDestination.to_cloud_watch_logs(
                logs.LogGroup(
                    self, "VPCFlowLogGroup",
                    retention=logs.RetentionDays.ONE_WEEK,
                    removal_policy=RemovalPolicy.DESTROY
                )
            )
        )
        
    def create_s3_bucket(self):
        """Create S3 bucket for image storage with security best practices"""
        self.s3_bucket = s3.Bucket(
            self, "FotoShrImageBucket",
            bucket_name=f"fotoshr-images-{self.env_name}-{self.account}",
            # Security best practices
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=True,
            # Lifecycle management
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteIncompleteMultipartUploads",
                    abort_incomplete_multipart_upload_after=Duration.days(1)
                ),
                s3.LifecycleRule(
                    id="TransitionToIA",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(30)
                        )
                    ]
                )
            ],
            # CORS for web access
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.HEAD],
                    allowed_origins=["*"],  # Will be restricted later
                    allowed_headers=["*"],
                    max_age=3000
                )
            ],
            removal_policy=RemovalPolicy.RETAIN if self.env_name == "prod" else RemovalPolicy.DESTROY
        )
        
    def create_rds_database(self):
        """Create RDS PostgreSQL database with security best practices"""
        
        # Create security group for RDS
        self.db_security_group = ec2.SecurityGroup(
            self, "DatabaseSecurityGroup",
            vpc=self.vpc,
            description="Security group for FotoShr RDS database",
            allow_all_outbound=False
        )
        
        # Create DB subnet group in isolated subnets
        self.db_subnet_group = rds.SubnetGroup(
            self, "DatabaseSubnetGroup",
            description="Subnet group for FotoShr database",
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            )
        )
        
        # Create parameter group for PostgreSQL optimization
        self.db_parameter_group = rds.ParameterGroup(
            self, "DatabaseParameterGroup",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_15_7
            ),
            parameters={
                "shared_preload_libraries": "pg_stat_statements",
                "log_statement": "all",
                "log_min_duration_statement": "1000",
                "max_connections": "200"
            }
        )
        
        # Create RDS instance
        self.database = rds.DatabaseInstance(
            self, "FotoShrDatabase",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_15_7
            ),
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T3,
                ec2.InstanceSize.MICRO
            ),
            credentials=rds.Credentials.from_generated_secret(
                "fotoshr_admin",
                secret_name=f"fotoshr-db-credentials-{self.env_name}"
            ),
            database_name="fotoshr",
            allocated_storage=20,
            max_allocated_storage=100,
            storage_type=rds.StorageType.GP2,
            
            # Security configurations
            vpc=self.vpc,
            subnet_group=self.db_subnet_group,
            security_groups=[self.db_security_group],
            parameter_group=self.db_parameter_group,
            
            # Backup and maintenance
            backup_retention=Duration.days(7 if self.env_name == "prod" else 1),
            delete_automated_backups=False if self.env_name == "prod" else True,
            deletion_protection=True if self.env_name == "prod" else False,
            
            # Monitoring
            monitoring_interval=Duration.seconds(60),
            enable_performance_insights=True,
            performance_insight_retention=rds.PerformanceInsightRetention.DEFAULT,
            
            # Encryption
            storage_encrypted=True,
            
            removal_policy=RemovalPolicy.RETAIN if self.env_name == "prod" else RemovalPolicy.DESTROY
        )
        
    def create_iam_roles(self):
        """Create IAM roles with least privilege access"""
        
        # ECS Task Execution Role (for ECS agent)
        self.ecs_execution_role = iam.Role(
            self, "ECSExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AmazonECSTaskExecutionRolePolicy")
            ],
            inline_policies={
                "SecretsManagerAccess": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "secretsmanager:GetSecretValue"
                            ],
                            resources=[
                                self.database.secret.secret_arn,
                                f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:fotoshr-app-secrets-{self.env_name}-*"
                            ]
                        )
                    ]
                )
            }
        )
        
        # ECS Task Role (for application)
        self.ecs_task_role = iam.Role(
            self, "ECSTaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            inline_policies={
                "S3Access": iam.PolicyDocument(
                    statements=[
                        # S3 bucket access for image storage
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:GetObject",
                                "s3:PutObject",
                                "s3:DeleteObject"
                            ],
                            resources=[f"{self.s3_bucket.bucket_arn}/uploads/*"]
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:ListBucket"
                            ],
                            resources=[self.s3_bucket.bucket_arn],
                            conditions={
                                "StringLike": {
                                    "s3:prefix": ["uploads/*"]
                                }
                            }
                        )
                    ]
                ),
                "SecretsManagerAccess": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "secretsmanager:GetSecretValue"
                            ],
                            resources=[
                                self.database.secret.secret_arn,
                                f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:fotoshr-app-secrets-{self.env_name}-*"
                            ]
                        )
                    ]
                ),
                "CloudWatchLogs": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "logs:CreateLogStream",
                                "logs:PutLogEvents"
                            ],
                            resources=[
                                f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws/ecs/fotoshr-{self.env_name}:*"
                            ]
                        )
                    ]
                )
            }
        )
        
        # RDS Enhanced Monitoring Role
        self.rds_monitoring_role = iam.Role(
            self, "RDSMonitoringRole",
            assumed_by=iam.ServicePrincipal("monitoring.rds.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AmazonRDSEnhancedMonitoringRole")
            ]
        )
        
    def create_ecs_cluster(self):
        """Create ECS cluster with security best practices"""
        
        # Create ECS cluster
        self.ecs_cluster = ecs.Cluster(
            self, "FotoShrCluster",
            vpc=self.vpc,
            container_insights=True
        )
        
        # Create security group for ECS tasks
        self.ecs_security_group = ec2.SecurityGroup(
            self, "ECSSecurityGroup",
            vpc=self.vpc,
            description="Security group for FotoShr ECS tasks",
            allow_all_outbound=True
        )
        
        # Allow ECS to connect to RDS
        self.db_security_group.add_ingress_rule(
            peer=self.ecs_security_group,
            connection=ec2.Port.tcp(5432),
            description="Allow ECS tasks to connect to PostgreSQL"
        )
        
        # Create CloudWatch log group
        self.log_group = logs.LogGroup(
            self, "FotoShrLogGroup",
            log_group_name=f"/aws/ecs/fotoshr-{self.env_name}",
            retention=logs.RetentionDays.ONE_WEEK if self.env_name == "dev" else logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY
        )
        
    def create_load_balancer(self):
        """Create Application Load Balancer with security best practices"""
        
        # Create security group for ALB
        self.alb_security_group = ec2.SecurityGroup(
            self, "ALBSecurityGroup",
            vpc=self.vpc,
            description="Security group for FotoShr Application Load Balancer",
            allow_all_outbound=False
        )
        
        # Get allowed IP addresses from context or default
        allowed_ips_count = int(self.node.try_get_context("allowed_ips_count") or 1)
        allowed_ips = []
        
        # Read IPs from separate context values
        for i in range(allowed_ips_count):
            ip = self.node.try_get_context(f"allowed_ip_{i}")
            if ip:
                allowed_ips.append(ip)
        
        # Default IPs if none provided
        if not allowed_ips:
            allowed_ips = [
                "3.96.41.45/32",  # Specified IP address
                # Your IP will be added during deployment
            ]
        
        # Allow HTTP traffic only from specified IP addresses
        for i, ip in enumerate(allowed_ips):
            self.alb_security_group.add_ingress_rule(
                peer=ec2.Peer.ipv4(ip),
                connection=ec2.Port.tcp(80),
                description=f"Allow HTTP traffic from authorized IP {i+1}: {ip}"
            )
            
            # Prepare for HTTPS if needed later
            self.alb_security_group.add_ingress_rule(
                peer=ec2.Peer.ipv4(ip),
                connection=ec2.Port.tcp(443),
                description=f"Allow HTTPS traffic from authorized IP {i+1}: {ip}"
            )
        
        # Allow ALB to reach ECS tasks
        self.alb_security_group.add_egress_rule(
            peer=self.ecs_security_group,
            connection=ec2.Port.tcp(5000),
            description="Allow ALB to reach ECS tasks"
        )
        
        # Allow ECS tasks to receive traffic from ALB
        self.ecs_security_group.add_ingress_rule(
            peer=self.alb_security_group,
            connection=ec2.Port.tcp(5000),
            description="Allow ALB to reach ECS tasks"
        )
        
        # Create Application Load Balancer
        self.load_balancer = elbv2.ApplicationLoadBalancer(
            self, "FotoShrALB",
            vpc=self.vpc,
            internet_facing=True,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PUBLIC
            ),
            security_group=self.alb_security_group,
            # Enable deletion protection for production
            deletion_protection=True if self.env_name == "prod" else False
        )
        
        # Create target group for ECS service
        self.target_group = elbv2.ApplicationTargetGroup(
            self, "FotoShrTargetGroup",
            vpc=self.vpc,
            port=5000,
            protocol=elbv2.ApplicationProtocol.HTTP,
            target_type=elbv2.TargetType.IP,
            health_check=elbv2.HealthCheck(
                enabled=True,
                healthy_http_codes="200",
                path="/health",
                protocol=elbv2.Protocol.HTTP,
                timeout=Duration.seconds(10),
                interval=Duration.seconds(30),
                healthy_threshold_count=2,
                unhealthy_threshold_count=3
            ),
            deregistration_delay=Duration.seconds(30)
        )
        
        # Create HTTP listener (will redirect to HTTPS in production)
        self.http_listener = self.load_balancer.add_listener(
            "HTTPListener",
            port=80,
            protocol=elbv2.ApplicationProtocol.HTTP,
            default_action=elbv2.ListenerAction.forward([self.target_group])
        )
        
    def create_fargate_service(self):
        """Create ECS Fargate service and task definition"""
        
        # Create application secrets in Secrets Manager
        self.app_secrets = secretsmanager.Secret(
            self, "FotoShrAppSecrets",
            secret_name=f"fotoshr-app-secrets-{self.env_name}",
            description="Application secrets for FotoShr",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template='{"SECRET_KEY": ""}',
                generate_string_key="SECRET_KEY",
                password_length=50,
                exclude_characters=' "\\\'@/\\'
            )
        )
        
        # Create task definition
        self.task_definition = ecs.FargateTaskDefinition(
            self, "FotoShrTaskDefinition",
            family=f"fotoshr-{self.env_name}",
            cpu=512,  # 0.5 vCPU
            memory_limit_mib=1024,  # 1 GB RAM
            execution_role=self.ecs_execution_role,
            task_role=self.ecs_task_role
        )
        
        # Add container to task definition
        self.container = self.task_definition.add_container(
            "FotoShrContainer",
            image=ecs.ContainerImage.from_registry("046668999526.dkr.ecr.us-east-1.amazonaws.com/fotoshr:latest"),
            essential=True,
            logging=ecs.LogDrivers.aws_logs(
                stream_prefix="fotoshr",
                log_group=self.log_group
            ),
            environment={
                "FLASK_ENV": "production",
                "HOST": "0.0.0.0",
                "PORT": "5000",
                "AWS_REGION": self.region,
                "S3_BUCKET": self.s3_bucket.bucket_name,
                "S3_KEY_PREFIX": "uploads/",
                "UPLOAD_FOLDER": "static/uploads",
                "MAX_CONTENT_LENGTH": "16777216"
            },
            secrets={
                # Database connection components - app will construct DATABASE_URL
                "RDS_HOSTNAME": ecs.Secret.from_secrets_manager(
                    self.database.secret,
                    field="host"
                ),
                "RDS_PORT": ecs.Secret.from_secrets_manager(
                    self.database.secret,
                    field="port"
                ),
                "RDS_DB_NAME": ecs.Secret.from_secrets_manager(
                    self.database.secret,
                    field="dbname"
                ),
                "RDS_USERNAME": ecs.Secret.from_secrets_manager(
                    self.database.secret,
                    field="username"
                ),
                "RDS_PASSWORD": ecs.Secret.from_secrets_manager(
                    self.database.secret,
                    field="password"
                ),
                # Application secrets
                "SECRET_KEY": ecs.Secret.from_secrets_manager(
                    self.app_secrets,
                    field="SECRET_KEY"
                )
            },
            health_check=ecs.HealthCheck(
                command=["CMD-SHELL", "curl -f http://localhost:5000/health || exit 1"],
                interval=Duration.seconds(30),
                timeout=Duration.seconds(10),
                retries=5,
                start_period=Duration.seconds(60)  # Give 60 seconds for startup
            )
        )
        
        # Add port mapping
        self.container.add_port_mappings(
            ecs.PortMapping(
                container_port=5000,
                protocol=ecs.Protocol.TCP
            )
        )
        
        # Create ECS Fargate service
        self.fargate_service = ecs.FargateService(
            self, "FotoShrFargateService",
            cluster=self.ecs_cluster,
            task_definition=self.task_definition,
            desired_count=2 if self.env_name == "prod" else 1,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[self.ecs_security_group],
            assign_public_ip=False,
            # Health check grace period
            health_check_grace_period=Duration.seconds(300),
            # Service auto scaling
            enable_execute_command=True,  # For debugging
            # Circuit breaker for safe deployments
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True)
        )
        
        # Attach service to target group
        self.fargate_service.attach_to_application_target_group(self.target_group)
        
        # Auto scaling configuration
        self.setup_auto_scaling()
        
    def setup_auto_scaling(self):
        """Configure auto scaling for ECS service"""
        
        # Create scalable target
        scalable_target = self.fargate_service.auto_scale_task_count(
            min_capacity=1,
            max_capacity=10 if self.env_name == "prod" else 3
        )
        
        # CPU-based scaling
        scalable_target.scale_on_cpu_utilization(
            "CPUScaling",
            target_utilization_percent=70,
            scale_in_cooldown=Duration.seconds(300),
            scale_out_cooldown=Duration.seconds(300)
        )
        
        # Memory-based scaling
        scalable_target.scale_on_memory_utilization(
            "MemoryScaling",
            target_utilization_percent=80,
            scale_in_cooldown=Duration.seconds(300),
            scale_out_cooldown=Duration.seconds(300)
        )
        
        # Request-based scaling (ALB target group)
        scalable_target.scale_on_request_count(
            "RequestScaling",
            requests_per_target=1000,
            target_group=self.target_group,
            scale_in_cooldown=Duration.seconds(300),
            scale_out_cooldown=Duration.seconds(300)
        )

        # Output key values
        cdk.CfnOutput(self, "S3BucketName", value=self.s3_bucket.bucket_name)
        cdk.CfnOutput(self, "DatabaseEndpoint", value=self.database.instance_endpoint.hostname)
        cdk.CfnOutput(self, "DatabaseSecretArn", value=self.database.secret.secret_arn)
        cdk.CfnOutput(self, "ECSClusterName", value=self.ecs_cluster.cluster_name)
        cdk.CfnOutput(self, "VPCId", value=self.vpc.vpc_id)
        cdk.CfnOutput(self, "LoadBalancerDNS", value=self.load_balancer.load_balancer_dns_name)
        cdk.CfnOutput(self, "LoadBalancerHostedZone", value=self.load_balancer.load_balancer_canonical_hosted_zone_id)
        cdk.CfnOutput(self, "ApplicationURL", value=f"http://{self.load_balancer.load_balancer_dns_name}")
        cdk.CfnOutput(self, "ECSServiceName", value=self.fargate_service.service_name)